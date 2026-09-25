# STM Viewer — Web Edition

A browser-based viewer for visualizing **VASP PARCHG** data as simulated scanning tunnelling microscopy (STM) images.

The application runs entirely in the browser. No installation, Python environment, or server-side processing is required.

## Features

- Load VASP `PARCHG` files directly from your computer
- Iso-height STM visualization
- Iso-current / constant-current visualization
- Adjustable Z cut (`Zc`)
- Adjustable percentile (`Pc`) for iso-current calculations
- Gaussian smoothing (`σ`)
- Repeat the unit cell along X and Y
- Multiple STM-oriented colour maps
- Manual `vmin` / `vmax` control
- Interactive zoom and cursor readout
- Display of grid dimensions and lattice parameters
- Export the STM image as PNG
- Export calculated STM data as text
- Support for large PARCHG files using browser-side background processing
- No PARCHG data is uploaded to a remote server

## Live use

If the project is published with **GitHub Pages**, the viewer can be opened directly in a web browser.

Otherwise, download the repository and open:

```text
index.html
```

in a modern browser.

## Repository structure

A minimal repository can look like this:

```text
STM-Viewer/
├── index.html
├── README.md
├── LICENSE
└── .gitignore
```

Optional screenshots or example material can be placed in separate folders:

```text
STM-Viewer/
├── index.html
├── README.md
├── LICENSE
├── .gitignore
├── images/
└── examples/
```

## How to use

1. Open `index.html` in your browser.
2. Click **Load PARCHG**.
3. Select a VASP `PARCHG` file.
4. Wait for the file to be parsed and the STM image to be generated.
5. Adjust the visualization parameters as required.
6. Click **Apply** when needed.
7. Use **Image** to save the current STM image as PNG.
8. Use **Data** to save the calculated STM data as a text file.

Large PARCHG files can require additional processing time depending on the grid size and the selected STM mode.

## Parameters

| Parameter | Description |
|---|---|
| **Iso Height** | Displays the charge-density slice at a selected Z grid index. |
| **Iso Current** | Calculates a constant-current-like surface by finding the Z position whose density is closest to a selected reference density. |
| **Px** | Number of repetitions along the first in-plane lattice direction. |
| **Py** | Number of repetitions along the second in-plane lattice direction. |
| **Zc** | Z grid index used as the reference height. |
| **Pc** | Percentile used to determine the reference density in iso-current mode. |
| **σ** | Gaussian smoothing strength in pixels. Set to `0` for no smoothing. |
| **Cmap** | Colour map used for rendering the STM image. |
| **min** | Optional manual minimum value for colour scaling. |
| **max** | Optional manual maximum value for colour scaling. |

## STM modes

### Iso Height

Iso-height mode displays a two-dimensional charge-density slice at a fixed Z index:

```text
ρ(x, y, Zc)
```

This is useful for inspecting the spatial variation of the calculated charge density at a selected height above the surface.

### Iso Current

Iso-current mode searches over a range of Z values and determines, for each `(x, y)` position, the Z index whose charge density is closest to a reference density.

The reference density is determined from the selected percentile (`Pc`) of the average charge density across the search region.

The resulting image represents a constant-current-like STM topography expressed as Z-grid height.

## Gaussian smoothing

The `σ` control applies Gaussian smoothing to the STM data.

Typical values:

```text
σ = 0.0    no smoothing
σ = 0.5    light smoothing
σ = 1.0    moderate smoothing
σ = 2.0    stronger STM-like broadening
```

The appropriate value depends on the grid resolution and the appearance required for the simulated STM image.

## Colour maps

The viewer includes several colour maps suitable for STM visualization, including:

- `blue_orange_yellow`
- `black_blue_orange`
- `black_blue_yellow`
- `black_yellow_white`
- `hot`
- `hot_r`
- `viridis`
- `plasma`
- `inferno`
- `magma`
- `turbo`
- `gray`
- `Blues`
- `coolwarm`

The colour scale can also be controlled manually using the `min` and `max` fields.

## Image export

Click **Image** to save the current visualization as a PNG image.

Where supported, the browser will display a **Save As** dialog. On browsers without this capability, the image is downloaded using the browser's normal download mechanism.

The exported image includes the STM plot and colour bar.

## Data export

Click **Data** to save the calculated STM data as a text file.

The exported file contains three columns:

```text
X Y Z
```

where:

- `X` is the real-space X coordinate in Å
- `Y` is the real-space Y coordinate in Å
- `Z` is the calculated STM value

For iso-height mode, `Z` represents charge density.

For iso-current mode, `Z` represents the selected height in grid-index units.

## PARCHG files

The viewer expects a complete VASP `PARCHG` file containing the volumetric charge-density grid.

For a grid with dimensions:

```text
NX × NY × NZ
```

the density block must contain:

```text
NX × NY × NZ
```

values.

If the viewer reports an error such as:

```text
Expected 3732480 density values, got 1819247
```

the file is incomplete or has been truncated during copying, transfer, download, or upload.

For large VASP files, it can be useful to verify the original file size before transferring it.

On Linux:

```bash
ls -lh PARCHG
stat -c %s PARCHG
```

Compressing the file before transfer can also help:

```bash
gzip -k PARCHG
```

## Privacy

PARCHG processing is performed locally in the browser.

The application does not require the PARCHG file to be uploaded to a web server. When used from GitHub Pages, the application itself is downloaded from GitHub, but the selected PARCHG file is processed locally by the browser.

## Browser support

A recent desktop browser is recommended.

Good choices include:

- Google Chrome
- Microsoft Edge
- Chromium-based browsers
- Firefox
- Safari

For very large PARCHG files, a 64-bit desktop browser with sufficient available memory is recommended.

The native **Save As** file picker is browser-dependent. If it is unavailable, the viewer falls back to a normal browser download.

## GitHub Pages

The application is suitable for hosting with GitHub Pages because it is a static HTML/JavaScript application.

To publish it:

1. Rename the main application file to `index.html`.
2. Push the repository to GitHub.
3. Open the repository on GitHub.
4. Go to **Settings → Pages**.
5. Under **Build and deployment**, select **Deploy from a branch**.
6. Select your main branch and the repository root.
7. Save the configuration.

GitHub will provide a public URL for the STM Viewer.

## Recommended `.gitignore`

Large VASP calculation files normally should not be committed to the repository.

Example:

```gitignore
# VASP calculation files
PARCHG
PARCHG.*
CHGCAR
WAVECAR
OUTCAR
vasprun.xml

# Generated STM output
STM_*.png
STM_*.txt

# Operating-system files
.DS_Store
Thumbs.db
```

If you want to provide an example PARCHG, use a deliberately small test system and explicitly add that file to the repository.

## Scientific note

This viewer is intended as a visualization and analysis tool for VASP charge-density data. The interpretation of simulated STM contrast depends on the calculation setup, electronic structure, selected height/current parameters, energy range represented by the PARCHG data, and other simulation choices.

Results should therefore be interpreted together with the underlying VASP calculation parameters.

## Contributing

Bug reports, improvements, and pull requests are welcome.

Useful contributions may include:

- support for additional VASP volumetric formats
- performance improvements for very large grids
- additional colour maps
- alternative STM rendering methods
- improved export formats
- UI and accessibility improvements

## Disclaimer

This project is an independent visualization tool for VASP-generated data. VASP is developed and distributed separately by the Vienna Ab initio Simulation Package team.

## License
This repository, including the source code and configuration files contained in its project directories, is licensed under the MIT License.

You are free to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the software, subject to the terms of the MIT License.

See the LICENSE file for the full license text.

