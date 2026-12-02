<div align="center">

# Atomistic

### Live deployment: [jccp-pro.github.io/atomistic](https://jccp-pro.github.io/atomistic/)

**Computational materials science tools: structure exploration with machine-learning potentials and STM image simulation in the browser.**

[![Live site](https://img.shields.io/badge/Live_site-GitHub_Pages-4a9eff?style=for-the-badge&logo=github)](https://jccp-pro.github.io/atomistic/)
[![STM Viewer](https://img.shields.io/badge/Open-STM_Viewer-ff7a2f?style=for-the-badge)](https://jccp-pro.github.io/atomistic/project-2/STM_Viewer.html)

![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?logo=pytorch&logoColor=white)
![ASE](https://img.shields.io/badge/ASE-Atomic_Simulation_Environment-2E7D32)
![MACE](https://img.shields.io/badge/MACE-ML_potential-6A1B9A)
![DFT-D3](https://img.shields.io/badge/DFT--D3(BJ)-torch--dftd-455A64)
![HTML5](https://img.shields.io/badge/HTML5-E34F26?logo=html5&logoColor=white)
![CSS3](https://img.shields.io/badge/CSS3-1572B6?logo=css&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-F7DF1E?logo=javascript&logoColor=black)
![VASP](https://img.shields.io/badge/VASP-PARCHG-00897B)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

</div>

---

## Projects

| Project | What it does | Stack | Links |
|---|---|---|---|
| **MACE + D3 Minima Hopping** | Explores low-energy atomic structures with MD escapes and BFGS relaxations | Python · PyTorch · ASE · MACE · torch-dftd | [Docs](project-1/README.md) · [Code](project-1/main.py) · [Page](https://jccp-pro.github.io/atomistic/project-1/) |
| **STM Viewer** | Simulates STM images from VASP `PARCHG` files | HTML · CSS · JavaScript · Canvas · Web Workers | [Docs](project-2/README.md) · [**Live app**](https://jccp-pro.github.io/atomistic/project-2/STM_Viewer.html) |

## Quick start

```bash
git clone https://github.com/jccp-pro/atomistic.git
cd atomistic
```

**STM Viewer:** open `project-2/STM_Viewer.html` in a modern browser and click **Load Demo Data**.

**Minima hopping:** requires a MACE model and an initial structure (neither is included). See the [setup guide](project-1/README.md#quick-start).

## Repository structure

```text
atomistic/
├── index.html            # Landing page for both projects
├── .nojekyll             # Serve files as they are on GitHub Pages
├── LICENSE
├── README.md
├── project-1/            # MACE + D3 minima-hopping workflow
│   ├── index.html        # Project page
│   ├── main.py
│   ├── config.yaml
│   └── README.md
└── project-2/            # Web STM viewer
    ├── STM_Viewer.html   # Self-contained application
    └── README.md
```

## Deployment

The site is static and has no build step. It is served by **GitHub Pages** from the `main` branch, root folder
(**Settings → Pages → Deploy from a branch → `main` / `(root)`**). Every push to `main` then updates the site.

To preview it locally:

```bash
python -m http.server 8000   # then open http://localhost:8000
```

## License

Released under the [MIT License](LICENSE).
