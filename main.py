import os
import torch
import yaml
import ase.io
import numpy as np
from ase.constraints import FixAtoms
from ase.io.trajectory import Trajectory
from ase.md.nvtberendsen import NVTBerendsen
from ase import units
from ase.md.velocitydistribution import MaxwellBoltzmannDistribution
from ase.optimize import BFGS
from loguru import logger
import matplotlib
matplotlib.use("Agg")  # Non-interactive backend for HPC environments
import matplotlib.pyplot as plt

from mace.calculators import MACECalculator
from torch_dftd.torch_dftd3_calculator import TorchDFTD3Calculator
from ase.calculators.calculator import Calculator, all_changes

logger.add("pre_md.log", format="{time} {level} {message}", level="INFO", rotation="1 MB")


class SumCalculator(Calculator):
    implemented_properties = ['energy', 'forces']

    def __init__(self, calculators):
        super().__init__()
        self.calculators = calculators

    def calculate(self, atoms=None, properties=['energy', 'forces'], system_changes=all_changes):
        self.results = {}
        for prop in properties:
            if prop == 'energy':
                self.results[prop] = sum(calc.get_potential_energy(atoms) for calc in self.calculators)
            elif prop == 'forces':
                self.results[prop] = sum(calc.get_forces(atoms) for calc in self.calculators)
            else:
                raise NotImplementedError(f"Property '{prop}' not supported in SumCalculator.")


def get_layers(atoms, direction=(0, 0, 1), tolerance=0.1):
    direction = np.array(direction) / np.linalg.norm(direction)
    projections = atoms.get_positions().dot(direction)
    sorted_indices = np.argsort(projections)

    layers = np.zeros(len(atoms), dtype=int)
    current_layer = 0
    layers[sorted_indices[0]] = current_layer
    last_proj = projections[sorted_indices[0]]

    for i in sorted_indices[1:]:
        if abs(projections[i] - last_proj) > tolerance:
            current_layer += 1
            last_proj = projections[i]
        layers[i] = current_layer

    return layers, len(set(layers))


def apply_constraints(atoms, num_layers_to_fix=2, direction=(0, 0, 1), tolerance=0.1):
    tags, _ = get_layers(atoms, direction=direction, tolerance=tolerance)
    bottom_tags = sorted(set(tags))[:num_layers_to_fix]
    fixed_indices = [i for i, tag in enumerate(tags) if tag in bottom_tags]
    atoms.set_constraint(FixAtoms(indices=fixed_indices))
    logger.info(f"Fixed {len(fixed_indices)} atoms in the bottom {num_layers_to_fix} layers.")


def ensure_pbc_and_cell(atoms):
    """
    Ensure the Atoms object has a well-defined unit cell and periodic boundary
    conditions set before writing a CIF file.

    CIF format requires:
      - A non-zero, non-singular cell (lattice vectors)
      - pbc=True on the periodic directions

    If the cell is missing or degenerate a minimal bounding-box cell is
    constructed with 10 Å vacuum padding on every side so the CIF is still
    geometrically meaningful.  A warning is logged when this fallback is used.
    """
    atoms = atoms.copy()  # never mutate the caller's object

    cell = atoms.get_cell()
    cell_volume = abs(np.linalg.det(cell))

    if cell_volume < 1e-6:
        logger.warning(
            "Atoms object has no valid cell (volume < 1e-6 Å³). "
            "Building a bounding-box cell with 10 Å vacuum padding for CIF output."
        )
        pos = atoms.get_positions()
        if len(pos) == 0:
            # Pathological case: no atoms at all
            atoms.set_cell([20, 20, 20])
        else:
            lo = pos.min(axis=0)
            hi = pos.max(axis=0)
            padding = 10.0
            box = hi - lo + 2 * padding
            # Shift atoms so they sit inside the new box
            atoms.set_positions(pos - lo + padding)
            atoms.set_cell(box)

    # Set all three periodic boundary conditions to True so ASE writes
    # the correct _cell_length / _cell_angle CIF blocks.
    atoms.set_pbc([True, True, True])

    return atoms


def write_structure(atoms, base_path):
    """
    Write both XYZ and CIF files from a single Atoms object.

    Parameters
    ----------
    atoms     : ase.Atoms
    base_path : str   path WITHOUT extension, e.g. 'results/minimum_01_02'

    Returns
    -------
    tuple (xyz_path, cif_path)
    """
    xyz_path = base_path + ".xyz"
    cif_path = base_path + ".cif"

    # XYZ — unchanged behaviour
    ase.io.write(xyz_path, atoms)

    # CIF — needs valid cell + pbc
    atoms_for_cif = ensure_pbc_and_cell(atoms)
    ase.io.write(cif_path, atoms_for_cif)

    return xyz_path, cif_path


def plot_energy_vs_hops(all_hop_data, results_dir):
    """
    Plot energy as a function of cumulative hops across all starting configs.
    all_hop_data: list of dicts with keys 'config', 'hop', 'cumulative_hop', 'energy'
    """
    if not all_hop_data:
        logger.warning("No hop data to plot.")
        return

    cumulative_hops = [d["cumulative_hop"] for d in all_hop_data]
    energies        = [d["energy"]         for d in all_hop_data]
    config_ids      = [d["config"]         for d in all_hop_data]

    # Running global minimum line
    running_min = []
    current_min = float("inf")
    for e in energies:
        if e < current_min:
            current_min = e
        running_min.append(current_min)

    fig, ax = plt.subplots(figsize=(10, 5))

    # Colour each starting config differently
    unique_configs = sorted(set(config_ids))
    cmap = plt.cm.get_cmap("tab10", len(unique_configs))
    for idx, cfg in enumerate(unique_configs):
        xs = [d["cumulative_hop"] for d in all_hop_data if d["config"] == cfg]
        ys = [d["energy"]         for d in all_hop_data if d["config"] == cfg]
        ax.scatter(xs, ys, color=cmap(idx), label=f"Config {cfg}", zorder=3, s=60)

    ax.plot(cumulative_hops, running_min, color="black", linewidth=2,
            linestyle="--", label="Running global minimum", zorder=2)

    ax.set_xlabel("Cumulative hop number", fontsize=13)
    ax.set_ylabel("Energy (eV)", fontsize=13)
    ax.set_title("Minima Hopping: Energy vs Hops", fontsize=14)
    ax.legend(fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.tight_layout()

    plot_path = os.path.join(results_dir, "energy_vs_hops.png")
    fig.savefig(plot_path, dpi=150)
    plt.close(fig)
    logger.info(f"Energy vs hops plot saved to {plot_path}")
    print(f"  Plot saved: {plot_path}")


# === Load Configuration ===
os.environ["PYTORCH_ENABLE_MPS_FALLBACK"] = "1"

with open("config.yaml", "r") as file:
    config = yaml.safe_load(file)

num_configs = config.get("pre_anneal_md", {}).get("num_high_energy_configs", 1)
device = "cuda" if torch.cuda.is_available() else "cpu"
print(f"\nDevice selected for computation: {device}")
logger.info(f"Using device: {device}")

traj_file  = config["traj_file"]
input_file = config["input_file"]
atoms = ase.io.read(input_file)
apply_constraints(atoms)

mace_model_path = config["mace_model_path"]
if not os.path.exists(mace_model_path):
    raise FileNotFoundError(f"MACE model file not found: {mace_model_path}")

logger.info(f"Loading MACE model from: {mace_model_path}")
mace_calc    = MACECalculator(model_paths=[mace_model_path], device=device)
dftd3_calc   = TorchDFTD3Calculator(atoms=atoms, device=device, damping="bj")
combined_calc = SumCalculator([mace_calc, dftd3_calc])
atoms.set_calculator(combined_calc)

if config.get("optimize_initial", True):
    print("\nOptimizing the initial configuration before MD...")
    optimizer = BFGS(atoms, logfile="opt.log")
    optimizer.run(fmax=0.01)
    logger.info("Initial configuration optimized.")

# === Pre-Annealing MD ===
pre_md_config = config.get("pre_anneal_md", {})
highest_energy_structs = []

if pre_md_config.get("enable", False):
    md_temp      = pre_md_config.get("temperature", 400)
    md_timestep  = pre_md_config.get("timestep", 0.15) * units.fs
    equil_steps  = int(pre_md_config.get("equilibration_time", 3000) / pre_md_config["timestep"])
    prod_steps   = int(pre_md_config.get("production_time", 10000) / pre_md_config["timestep"])
    taut_md      = pre_md_config.get("taut", 100) * units.fs

    logger.info(f"Starting pre-annealing MD: T={md_temp} K, equil_steps={equil_steps}, prod_steps={prod_steps}")

    MaxwellBoltzmannDistribution(atoms, temperature_K=md_temp)
    NVTBerendsen(atoms, timestep=md_timestep, temperature_K=md_temp, taut=taut_md).run(equil_steps)
    logger.info("Equilibration complete.")

    dyn_prod = NVTBerendsen(atoms, timestep=md_timestep, temperature_K=md_temp, taut=taut_md)
    energy_struct_pairs = []

    with open("pre_md_energy.csv", "w") as f:
        f.write("Step,Energy_eV\n")
        for step in range(prod_steps):
            dyn_prod.run(1)
            energy = float(atoms.get_potential_energy())
            energy_struct_pairs.append((energy, atoms.copy()))
            f.write(f"{step},{energy:.6f}\n")
            if step % 100 == 0:
                logger.info(f"Step {step}/{prod_steps}: Energy = {energy:.6f} eV")

    energy_struct_pairs.sort(key=lambda x: x[0], reverse=True)
    highest_energy_structs = energy_struct_pairs[:num_configs]
    for idx, (e, _) in enumerate(highest_energy_structs):
        logger.info(f"Config {idx+1}: Energy = {e:.6f} eV")

# === Minima Hopping Implementation ===
minima_hopping_config = config.get("minima_hopping", {})
escape_temp      = float(minima_hopping_config.get("escape_temperature", 1200))
initial_min_temp = float(minima_hopping_config.get("initial_temperature", 300))
min_temp         = initial_min_temp
escape_steps     = int(minima_hopping_config.get("escape_md_steps", 200))
max_hops         = int(minima_hopping_config.get("max_hops", 10))
energy_tolerance = float(minima_hopping_config.get("energy_tolerance", 1e-3))
max_attempts     = int(minima_hopping_config.get("max_attempts", 3))

logger.info(
    f"Minima hopping parameters: escape_temp={escape_temp}, "
    f"energy_tolerance={energy_tolerance} (type: {type(energy_tolerance).__name__})"
)

results_dir = "MinimaHoppingResults"
os.makedirs(results_dir, exist_ok=True)

visited_energies = []


def is_new_minimum(energy, visited_energies, tolerance=1e-3):
    """Check if energy represents a new minimum. All values cast to float."""
    energy    = float(energy)
    tolerance = float(tolerance)
    for visited_e in visited_energies:
        if abs(energy - float(visited_e)) <= tolerance:
            return False
    return True


# === Tracking structures for global minimum and energy history ===
all_hop_data          = []   # list of dicts for CSV + plot
cumulative_hop_counter = 0
global_min_energy     = float("inf")
global_min_atoms      = None
global_min_source     = None  # which config/hop it came from

# === CSV file for energy vs hops ===
csv_path = os.path.join(results_dir, "energy_vs_hops.csv")
with open(csv_path, "w") as csv_f:
    csv_f.write("CumulativeHop,Config,LocalHop,Energy_eV,IsGlobalMinSoFar\n")

for i, (init_energy, atoms_init) in enumerate(highest_energy_structs):
    atoms = atoms_init.copy()
    atoms.set_calculator(combined_calc)
    apply_constraints(atoms)

    hop      = 0
    attempts = 0
    best_energy = float(atoms.get_potential_energy())

    logger.info(f"--- Starting Minima Hopping {i+1}/{num_configs} ---")
    print(f"\nStarting Minima Hopping {i+1}/{num_configs}")

    while hop < max_hops and attempts < max_attempts:
        logger.info(f"\n[Hop {hop}] Current minimum energy: {best_energy:.6f} eV")

        # MD escape
        MaxwellBoltzmannDistribution(atoms, temperature_K=escape_temp)
        dyn_escape = NVTBerendsen(atoms, timestep=0.15 * units.fs,
                                  temperature_K=escape_temp, taut=100 * units.fs)
        dyn_escape.run(escape_steps)

        # Local optimisation
        optimizer = BFGS(atoms, logfile=None)
        optimizer.run(fmax=0.01)
        new_energy = float(atoms.get_potential_energy())

        if is_new_minimum(new_energy, visited_energies, tolerance=energy_tolerance):
            visited_energies.append(float(new_energy))
            hop += 1
            cumulative_hop_counter += 1
            best_energy = float(new_energy)
            attempts = 0

            # Save individual minimum structure as both XYZ and CIF
            base_path = os.path.join(results_dir, f"minimum_{i+1:02d}_{hop:02d}")
            xyz_path, cif_path = write_structure(atoms, base_path)
            logger.info(
                f"New minimum accepted: {new_energy:.6f} eV\n"
                f"  XYZ -> {xyz_path}\n"
                f"  CIF -> {cif_path}"
            )

            # --- Update global minimum ---
            is_global = new_energy < global_min_energy
            if is_global:
                global_min_energy = new_energy
                global_min_atoms  = atoms.copy()
                global_min_source = (i + 1, hop)
                logger.info(f"*** New GLOBAL minimum: {global_min_energy:.6f} eV "
                             f"(config {i+1}, hop {hop}) ***")
                print(f"  *** New global minimum: {global_min_energy:.6f} eV "
                      f"(config {i+1}, hop {hop}) ***")

            # Record hop data
            record = {
                "cumulative_hop": cumulative_hop_counter,
                "config":         i + 1,
                "hop":            hop,
                "energy":         new_energy,
                "is_global_min":  is_global,
            }
            all_hop_data.append(record)

            # Append to CSV immediately (so data is preserved even if job is killed)
            with open(csv_path, "a") as csv_f:
                csv_f.write(
                    f"{cumulative_hop_counter},{i+1},{hop},"
                    f"{new_energy:.6f},{int(is_global)}\n"
                )

        else:
            attempts += 1
            min_temp *= 1.05
            logger.info("Minimum already visited. Increasing temperature and retrying...")

    logger.info(f"Minima Hopping {i+1} finished after {hop} hops.\n")

# === Save global minimum structure as both XYZ and CIF ===
if global_min_atoms is not None:
    global_base_path = os.path.join(results_dir, "global_minimum")
    global_xyz_path, global_cif_path = write_structure(global_min_atoms, global_base_path)
    cfg, hp = global_min_source
    summary = (
        f"\n{'='*55}\n"
        f"  GLOBAL MINIMUM FOUND\n"
        f"  Energy : {global_min_energy:.6f} eV\n"
        f"  Source : config {cfg}, local hop {hp}\n"
        f"  XYZ    : {global_xyz_path}\n"
        f"  CIF    : {global_cif_path}\n"
        f"{'='*55}\n"
    )
    print(summary)
    logger.info(summary)
else:
    logger.warning("No minima were found — global_minimum.xyz/cif were not written.")
    print("\nWarning: No minima were found. Check your config settings.")

# === Save energy vs hops plot ===
plot_energy_vs_hops(all_hop_data, results_dir)

logger.info(f"Energy vs hops CSV saved to {csv_path}")
print(f"\nAll results saved in: {results_dir}/")
print(f"  global_minimum.xyz")
print(f"  global_minimum.cif")
print(f"  energy_vs_hops.csv")
print(f"  energy_vs_hops.png")
