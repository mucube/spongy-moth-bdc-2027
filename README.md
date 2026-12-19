# Watching Ontario's Spongy Moth Outbreak from Space and from Phone Photos

Project for the STEM Fellowship 2026-27 High School Big Data Challenge. This repo has the manuscript and the code and data behind it.

The question: can free satellite images (Sentinel-2) and phone photos (iNaturalist) map spongy moth damage in Ontario and warn of the next outbreak a year early?

## What's here

| Folder | Contents |
| --- | --- |
| `manuscript/` | LaTeX source, compiled PDF, and the six figures in `figures/` |
| `code/` | Python scripts (see below) |
| `results/` | Tables behind the figures and numbers in the paper (CSV) |
| `data/` | Downloaded inputs that are small enough to keep: aerial survey polygons, iNaturalist counts, weather, 1.2 km block tables |
| `feasibility/` | The first one-tile test (tile 17TQK, 2021) |

## Main results

- Sentinel-2 flagged 132,092 ha of stripped forest in 2021 across 8 tiles. That is 5.7 times as much as in quiet years, but only 8% of the area Ontario's aerial survey mapped.
- On tiles it never saw in training, an AI model (gradient-boosted trees) scored AUC 0.72, against 0.56 for a simple NDVI-drop rule. A placebo test (the same model given 2024 images) still scored 0.58, so about half of that skill comes from recognising forest type and not damage. A model using only change features scored 0.67, and 0.53 on the placebo.
- 76% of the forest stripped in June 2021 had grown its leaves back by August.
- The iNaturalist sighting rate tracked damage across the province (Spearman rho = 0.98). In 20 km cells it added 0.04-0.07 AUC over observer effort alone.
- Dry summers came before growth in damage (rho = -0.58, p = 0.10, 2017-2025).
- In 2026 the sighting rate nearly doubled (12.9 per 1,000 moth records), as it did in 2019. But summer 2026 was wet, so we expect only a modest rise in 2027.

## Code

| Script | What it does |
| --- | --- |
| `code/s2_composites.py` | Lists Sentinel-2 L2A scenes on AWS, masks clouds, builds June-July and August NDVI/NDMI medians at 60 m, and rasterizes the aerial-survey polygons and ESA WorldCover forest mask for each tile |
| `code/s2_analysis.py` | Loads one tile into a per-pixel table and computes the drop below the 2023-2025 normal |
| `code/s2_blocks.py` | Groups pixels into 1.2 km blocks |
| `code/s2_main.py` | Satellite vs aerial totals, regreening, and recovery for all 8 tiles |
| `code/s2_classifier.py` | Leave-one-tile-out AI classifier |
| `code/spongy_moth_analysis.py` | Every analysis step in the order it was run: data downloads (Ontario LIO polygons, iNaturalist API, GHCN-Daily), early-warning models, the placebo test and all figures |
| `code/spongy_moth_feasibility.py` | The first one-tile test |

The scripts read `os.environ["CS_WORKDIR"]` as their working folder and keep downloads in `$CS_WORKDIR/.cache/`. Set that variable to any folder before running them. The Sentinel-2 composites (about 1.5 GB) are not in the repo. `s2_composites.py` rebuilds them from the public AWS bucket.

Python packages: numpy, pandas, scipy, scikit-learn, rasterio, geopandas, shapely, pyproj, matplotlib, pyarrow.

## Data sources

- Ontario Forest Insect Damage Event layer (Land Information Ontario), Open Government Licence - Ontario
- Sentinel-2 Level-2A Cloud-Optimized GeoTIFFs, Registry of Open Data on AWS (contains modified Copernicus Sentinel data)
- ESA WorldCover 2021 v200, CC-BY 4.0
- iNaturalist research-grade observations (each record keeps its own CC licence)
- NOAA GHCN-Daily

## Still to do

- Add author names, school and acknowledgements to the manuscript
- Recount words after final edits
