<div align="center">

# 🧭 MACE + D3 Minima-Hopping Workflow

**Explore low-energy atomic structures with a MACE machine-learning interatomic potential and a DFT-D3(BJ) dispersion correction.**

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![CUDA](https://img.shields.io/badge/CUDA-optional-76B900?logo=nvidia&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?logo=numpy&logoColor=white)
![ASE](https://img.shields.io/badge/ASE-2E7D32)
![MACE](https://img.shields.io/badge/MACE-mace--torch-6A1B9A)
![torch-dftd](https://img.shields.io/badge/DFT--D3(BJ)-torch--dftd-455A64)
![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C)
![YAML](https://img.shields.io/badge/Config-YAML-CB171E?logo=yaml&logoColor=white)
![Loguru](https://img.shields.io/badge/Logging-Loguru-FF9800)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE.txt)

[← All projects](../README.md) · [Quick start](#-quick-start) · [Configuration](#configuration) · [Output](#output) · [Limitations](#current-implementation-notes)

</div>

---

A Python/ASE **custom minima-hopping-style workflow**: it optionally relaxes the initial structure, runs NVT molecular dynamics to generate energetic starting structures, and then alternates finite-temperature MD escapes with local BFGS optimization to discover distinct minima.

## 🚀 Quick start

```bash
cd project-1
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install torch ase numpy pyyaml loguru matplotlib mace-torch torch-dftd
```

Then add your initial structure (`initial_config.cif`), set `mace_model_path` in `config.yaml` to your MACE model, and run:

```bash
python main.py
```

> [!IMPORTANT]
> The initial structure and the MACE model are **not included** in this repository.

For CUDA systems, install the PyTorch build matching your CUDA version before the other dependencies. On HPC systems, run the same command inside a scheduler job after loading the Python/CUDA environment.

## Overview

The workflow:

1. Reads an initial structure from `config.yaml`.
2. Detects atomic layers along the Cartesian **z direction**.
3. Freezes the bottom **two layers**.
4. Builds a combined potential:
   - MACE energy/forces
   - DFT-D3(BJ) energy/forces
5. Optionally optimizes the initial structure with BFGS.
6. Runs an NVT Berendsen pre-MD stage.
7. Selects the highest-energy MD snapshots as starting configurations.
8. For each selected configuration:
   - assigns Maxwell-Boltzmann velocities,
   - performs an MD escape trajectory,
   - locally optimizes the structure with BFGS,
   - checks whether the optimized energy represents a previously unseen minimum,
   - saves accepted minima as XYZ and CIF files.
9. Tracks the lowest energy found across all starting configurations.
10. Writes an energy history CSV and an energy-vs-hop plot.

## Workflow

```mermaid
flowchart TD
    A[Initial structure] --> B[Freeze bottom two layers]
    B --> C[MACE + DFT-D3 BJ calculator]
    C --> D[Optional BFGS optimization]
    D --> E[NVT Berendsen equilibration]
    E --> F[NVT production MD]
    F --> G[Select N highest-energy frames]
    G --> H[Assign velocities at escape T]
    H --> I[Short NVT escape MD]
    I --> J[BFGS local optimization]
    J --> K{New minimum by energy tolerance?}
    K -- yes --> L[Save XYZ/CIF and update global minimum]
    L --> H
    K -- no, retry up to max_attempts --> H
```

## Repository Layout

A working directory looks like this (`initial_config.cif` is supplied by you):

```text
.
├── config.yaml
├── initial_config.cif
├── main.py
└── README.md
```

The MACE model can be stored anywhere accessible to the job, provided `mace_model_path` points to it.

## Configuration

The script reads `config.yaml` from the current working directory.

Example:

```yaml
# Input
input_file: "initial_config.cif"

# MACE model
mace_model_path: "/path/to/model.model"

# Initial optimization
optimize_initial: true

# Pre-MD stage
pre_anneal_md:
  enable: true
  temperature: 300
  timestep: 0.15
  equilibration_time: 300
  production_time: 300
  taut: 100
  num_high_energy_configs: 5

# Minima-hopping-style search
minima_hopping:
  escape_temperature: 400
  initial_temperature: 300
  escape_md_steps: 200
  max_hops: 30
  energy_tolerance: 1e-3
  max_attempts: 3
```

### Active parameters

| Parameter | Meaning |
|---|---|
| `input_file` | Initial atomic structure read by ASE. |
| `mace_model_path` | Path to the trained MACE model. |
| `optimize_initial` | Enables/disables the initial BFGS relaxation. |
| `pre_anneal_md.enable` | Enables the NVT pre-MD stage. |
| `pre_anneal_md.temperature` | Temperature used during pre-MD, in K. |
| `pre_anneal_md.timestep` | MD timestep, interpreted in fs. |
| `pre_anneal_md.equilibration_time` | Equilibration duration divided by the timestep to determine the number of steps. |
| `pre_anneal_md.production_time` | Production duration divided by the timestep to determine the number of steps. |
| `pre_anneal_md.taut` | Berendsen thermostat coupling time, interpreted in fs. |
| `pre_anneal_md.num_high_energy_configs` | Number of highest-energy production snapshots used to seed the search. |
| `minima_hopping.escape_temperature` | Temperature used for MD escape trajectories. |
| `minima_hopping.escape_md_steps` | Number of MD steps in each escape trajectory. |
| `minima_hopping.max_hops` | Maximum number of accepted minima for each starting configuration. |
| `minima_hopping.energy_tolerance` | Two minima are treated as identical when their energies differ by no more than this value in eV. |
| `minima_hopping.max_attempts` | Maximum number of consecutive duplicate-minimum attempts before stopping a starting configuration. |

## Atomic Constraints

The script automatically groups atoms into layers using their projection along:

```python
direction = (0, 0, 1)
```

Layers are separated using a positional tolerance of `0.1 Å`.

The bottom two detected layers are frozen using ASE's `FixAtoms` constraint.

At present, the number of frozen layers, direction, and layer tolerance are hard-coded rather than read from `config.yaml`.

## Potential Energy Model

The total energy and force are evaluated as:

```text
E_total = E_MACE + E_DFT-D3
F_total = F_MACE + F_DFT-D3
```

The DFT-D3 calculator uses Becke-Johnson (`bj`) damping.

The script automatically chooses:

```text
cuda  -> when torch.cuda.is_available() is True
cpu   -> otherwise
```

## Initial Optimization

When:

```yaml
optimize_initial: true
```

the initial structure is optimized using ASE BFGS until:

```text
fmax = 0.01 eV/Å
```

The optimizer log is written to:

```text
opt.log
```

## Pre-MD Sampling

When `pre_anneal_md.enable` is enabled, the script performs:

1. Maxwell-Boltzmann velocity initialization.
2. NVT Berendsen equilibration.
3. NVT Berendsen production MD.
4. Potential-energy evaluation after every production step.
5. Storage of every production structure in memory.
6. Sorting of production structures by decreasing potential energy.
7. Selection of the requested number of highest-energy structures.

The production energy history is written to:

```text
pre_md_energy.csv
```

For the supplied configuration:

```yaml
timestep: 0.15
equilibration_time: 300
production_time: 300
```

the code performs:

```text
2000 equilibration steps
2000 production steps
```

because each duration is divided by the `0.15 fs` timestep.

## Minima-Hopping-Style Search

Selected starting configurations are processed one after another. The list of visited minima is shared among them, so a minimum found from one configuration counts as a duplicate for the following ones.

For every attempted hop, the script:

1. Assigns new Maxwell-Boltzmann velocities at `escape_temperature`.
2. Runs an NVT Berendsen escape trajectory.
3. Performs a BFGS geometry optimization to `fmax = 0.01 eV/Å`.
4. Evaluates the relaxed energy.
5. Compares the energy with all previously accepted minima.
6. Accepts the structure when no existing minimum is within `energy_tolerance`.
7. Saves the accepted minimum.
8. Updates the global minimum if appropriate.

### Minimum uniqueness criterion

Minimum identity is currently based only on energy:

```text
|E_new - E_visited| <= energy_tolerance
```

If this condition is true for any visited energy, the new result is considered a duplicate.

No structural fingerprint, RMSD comparison, symmetry analysis, or atomic-environment comparison is currently performed.

## Output

The main search output is written to:

```text
MinimaHoppingResults/
```

Example:

```text
MinimaHoppingResults/
├── minimum_01_01.xyz
├── minimum_01_01.cif
├── minimum_01_02.xyz
├── minimum_01_02.cif
├── ...
├── global_minimum.xyz
├── global_minimum.cif
├── energy_vs_hops.csv
└── energy_vs_hops.png
```

Additional files written in the working directory include:

```text
pre_md.log
opt.log
pre_md_energy.csv
```

### `energy_vs_hops.csv`

The CSV contains:

```text
CumulativeHop,Config,LocalHop,Energy_eV,IsGlobalMinSoFar
```

This makes it possible to reconstruct the accepted-minimum sequence and identify when a new global minimum was discovered.

### `energy_vs_hops.png`

The plot shows:

- accepted minimum energies versus cumulative hop number,
- different starting configurations as separate scatter groups,
- the running global minimum as a dashed line.

## CIF Output Handling

Before a CIF file is written, the script checks that the structure has a valid unit cell.

If the cell is missing or degenerate, it builds a bounding box with `10 Å` of padding on each side.

For CIF output, periodic boundary conditions are then set to:

```python
[True, True, True]
```

This happens on a copy of the structure, so it does not modify the structure used for the simulation itself.

## Current Implementation Notes

Several keys exist in the supplied `config.yaml` but do **not currently affect the calculation**:

```yaml
traj_file
final_xyz
final_pdb
final_cif
optimize_final_structures
temperature
timestep
taut
log_interval
traj_interval
```

`traj_file` and `mace_model_path` must still be present in the file, otherwise the script stops with a `KeyError`.

In addition:

- `minima_hopping.initial_temperature` is loaded into a variable, but it is not used as the actual MD escape temperature.
- The code increases an internal `min_temp` by 5% after a duplicate minimum, but the following MD escape still uses the unchanged `escape_temperature`. Therefore the logged message about increasing the temperature does not currently change the dynamics.
- If `pre_anneal_md.enable` is `false`, no starting structures are added to the minima-hopping loop, so the search is effectively skipped.
- `traj_file` is read from the YAML file, but no ASE trajectory is currently written.
- The pre-MD stage stores a copy of every production frame in memory, which can become expensive for long runs or large systems.
- Distinct minima are identified only by total energy, so structurally different configurations with nearly identical energies may be treated as duplicates.
- The workflow uses fixed-temperature NVT sampling; there is currently no explicit simulated-annealing temperature ramp.
- The escape MD timestep (`0.15 fs`) and thermostat coupling time (`100 fs`) are hard-coded in the hopping loop instead of being taken from the top-level YAML values.

## Logging

The script uses Loguru and writes detailed runtime information to:

```text
pre_md.log
```

The log includes:

- selected compute device,
- number of frozen atoms,
- MACE model loading,
- pre-MD progress,
- selected high-energy configurations,
- minima-hopping progress,
- accepted minima,
- global-minimum updates,
- output file locations.

## Interpretation

This workflow is useful for exploring a potential-energy landscape with a MACE + dispersion energy model.

However, the current implementation should be described as a **custom minima-hopping-style search** rather than a complete implementation of the canonical minima-hopping algorithm. In particular, its duplicate detection is energy-only and its adaptive-temperature variable is not connected to the escape dynamics.

## Suggested Next Improvements

Useful improvements for a future version include:

- Make the number of frozen layers configurable.
- Use the updated escape temperature after duplicate minima.
- Fall back to the optimized initial structure when pre-MD is disabled.
- Write an ASE trajectory when `traj_file` is configured.
- Connect all currently unused YAML parameters.
- Add structural duplicate detection in addition to energy tolerance.
- Make the escape timestep and thermostat coupling configurable.
- Stream or subsample pre-MD frames instead of storing every frame.
- Add random seeds for reproducibility.
- Save environment/package versions with each run.
- Add command-line arguments for selecting the configuration file and results directory.
- Add automated tests for layer detection, minimum uniqueness, CIF writing, and configuration parsing.

## Reproducibility

For reproducible production calculations, record:

- the exact MACE model file,
- package versions,
- PyTorch/CUDA versions,
- initial structure,
- `config.yaml`,
- random seed,
- hardware/device used.

The current script does not explicitly set a random seed, so velocity initialization can lead to different trajectories between runs.

## License

Released under the [MIT License](LICENSE.txt).
