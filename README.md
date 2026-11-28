# PredictiveMaint-Pipeline

University data-cleansing project for the synthetic "Machine Degradation" dataset. The project cleans and validates readings, units, and ground truth data, then estimates Remaining Useful Life (RUL).

This dataset is synthetic and for educational purposes only.

## Project Structure

```
System/
├── README.md
├── requirements.txt
├── .gitignore
├── data/
│   ├── raw/            (read-only, provided externally)
│   ├── clean/
│   └── processed/
├── notebooks/
│   ├── 01_ingest.ipynb
│   ├── 02_eda.ipynb
│   ├── 03_cleaning.ipynb
│   ├── 04_validation.ipynb
│   ├── 05_integration_features.ipynb
│   └── 06_modeling.ipynb
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── ingest.py
│   ├── cleaning.py
│   ├── validation.py
│   ├── integration.py
│   ├── features.py
│   ├── modeling.py
│   └── run_pipeline.py
├── logs/problem_list.md
├── models/
└── reports/
    └── figures/
```

## Setup

1. Create a virtual environment (your choice of name):
   ```bash
   python -m venv .venv
   ```

2. Activate the virtual environment:
   - Windows: `.venv\Scripts\activate`
   - macOS/Linux: `source .venv/bin/activate`

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## How to run

**TODO:** Configure Jupyter and run notebooks in sequence: `ingest → eda → cleaning → validation → integration_features → modeling`. A `run_pipeline.py` entry point will be added once the pipeline logic is implemented.

--- 
**Note:** No analysis, cleaning, or modeling has been implemented yet. This is the project skeleton only.