# Healthcare Analytics — End-to-End Project

An end-to-end healthcare data analytics project: a **Synthetic Data Generator (SDG)** produces 1,000,000 realistic hospital encounters, a **Python + SQL Server ETL pipeline** loads them through a **Medallion architecture** (Staging → Bronze → Silver → Gold), and a **Power BI semantic model** sits on top for reporting.

---

##  Quick Start — How to Run & Generate the Data

Follow these steps in order.

### Step 1 — Clone the repo & install dependencies

```bash
git clone https://github.com/evehasnaa/healthcare-analysis-end-to-end-project-.git
cd healthcare-analysis-end-to-end-project-
```

**For data generation (SDG):** no pip installs required — the engine uses the Python standard library only. You just need **Python 3.9+** (3.11+ recommended) and **~2 GB free disk space**.

**For the ETL loader (optional, SQL Server stage):**

```bash
pip install -r Codebase/requirements.txt
```

This installs `pyodbc`, `pandas`, `pyarrow`, and `tqdm` (requires Python 3.11+).

### Step 2 — Run the SDG generation notebook

Open the notebook — it must stay in the same folder as the engine files:

```
1MRecords_SDG/
├── sdg_engine.py          # Reference terminologies (ICD-10, CPT, LOINC, RxNorm, supply kits)
├── sdg_engine_1m.py       # Production streaming generator (imports from sdg_engine.py)
└── sdg_generation.ipynb   # ← Run this, top to bottom
```

```bash
cd 1MRecords_SDG
jupyter notebook sdg_generation.ipynb
```

Run the cells **top to bottom**. The notebook executes three sequential stages:

| Stage | Rows | Purpose | Runtime |
|-------|------|---------|---------|
| 1 — Smoke Test | 1,000 | Engine initialises, reference data loads, all 9 checks pass | < 1 sec |
| 2 — Scale Test | 50,000 | Cross-domain correlations hold at meaningful sample size | ~7 sec |
| 3 — Production | 1,000,000 | Full dataset for the ETL pipeline (CSV + FHIR NDJSON) | ~2.4 min |

### Step 3 — Run the 50K scale test (Stage 2)

Stage 2 in the notebook runs:

```python
run_sdg(rows=50_000, chunk_size=10_000, output_dir="./test_50k")
```

Or equivalently from the command line:

```bash
python sdg_engine_1m.py --rows 50000 --chunk-size 10000 --seed 42 --output-dir ./test_50k --format csv --validate
```

**Expected:** all 9 validation checks PASS, ~7 seconds, CSV ≈ 31 MB. At 50K also confirm:

- **Severity → LOS** is monotonically increasing (Low < Moderate < High < Critical)
- **Staffing ratio → Incidents**: higher incident rate at ratio ≥ 6 vs ≤ 4
- **HEDIS HbA1c screening** = 100% for the diabetic cohort
- **Fraud upcoding rate** within 2–8% of encounters

 Fix any FAIL before moving to the 1M production run.

### Step 4 — Production run (1M rows)

Stage 3 in the notebook (or via CLI) generates the full dataset:

```bash
python sdg_engine_1m.py --rows 1000000 --chunk-size 10000 --seed 42 --output-dir ./output --format csv,ndjson --validate
```

Output:

| File | Size | Purpose |
|------|------|---------|
| `encounters_1m.csv` | ~618 MB | SQL Server bulk import (ETL pipeline input) |
| `fhir_1m.ndjson` | ~865 MB | FHIR R4 interoperability |
| `validation_report.json` | — | 9 automated statistical checks |

Add `--compress` to gzip the outputs (~267 MB total). Full details in [`PROCEDURE_1M_GENERATION.md`](PROCEDURE_1M_GENERATION.md).

---

## 🏗️ Pipeline Architecture (Medallion)

Once the data is generated, the ETL pipeline in `Codebase/` loads it into SQL Server:

```
encounters_1m.csv
   │
   ▼
[ Staging ]  ──►  [ Bronze ]  ──►  [ Silver ]  ──►  [ Gold Views ]  ──►  Power BI
 raw landing      typed raw        cleaned &         star-schema         semantic model
 table            history          conformed         dims + facts        & report
```

Run the SQL scripts **in numeric order** against your SQL Server instance:

| Order | Script | Role |
|-------|--------|------|
| 0 | `00_initDatabase.sql` | Create the database (`00_teardown.sql` resets everything) |
| 1 | `01_createStagingTable.sql` | Raw landing table for the CSV |
| 2 | `02_createBronzeTable.sql` | Bronze layer table |
| 3 | `03_usp_loadFromStaging.sql` | Stored proc: Staging → Bronze |
| 4 | `04_createSilverTable.sql` | Silver layer (cleaned, typed) |
| 5 | `05_usp_loadFromBronze.sql` | Stored proc: Bronze → Silver |
| 6 | `06_usp_createOrAlterViews.sql` | Gold views (star schema: dims + fact) |

Then load the CSV with the Python loader (configure the connection in `Codebase/config.ini` first):

```bash
cd Codebase
python healthcareDataLoader.py     # or run healthcareDataLoader.ipynb
```

The Gold views feed the Power BI semantic model in `Power_BI_Layer/` — dimensions (Patient, Surgeon, Nurse, Payer, Diagnosis, Procedure, Unit, Surgical Kit, Encounter Date, Safety Incident) and a fact table (`vw_fact_encounter`) with a dedicated measures table.

---

## 📁 Project Structure

```
healthcare-analysis-end-to-end-project-/
│
├── 1MRecords_SDG/               # Synthetic Data Generator
│   ├── sdg_engine.py            #   Reference data & terminologies (100-record engine)
│   ├── sdg_engine_1m.py         #   Production 1M streaming generator
│   ├── sdg_generation.ipynb     #   Run notebook: smoke → 50K → 1M
│   └── 2Parquet.py              #   Optional CSV → Parquet conversion
│
├── Codebase/                    # ETL pipeline (Python + T-SQL)
│   ├── 00–06 *.sql              #   Medallion scripts: init, staging, bronze, silver, gold views
│   ├── healthcareDataLoader.py  #   Chunked CSV → SQL Server loader
│   ├── healthcareDataLoader.ipynb
│   ├── config.ini               #   DB connection settings
│   └── requirements.txt         #   Loader dependencies
│
├── Power_BI_Layer/              # Power BI project (PBIP format)
│   ├── Healthcare Analytics.SemanticModel/   # TMDL tables, relationships, measures
│   └── Healthcare Analytics.Report/          # Report definition & visuals
│
├── Exploration/                 # Interactive HTML docs (workflow, measures, dashboard demo)
├── Documents/                   # Data dictionary, research doc, reference guide
├── Deliverables/                # Final outputs
├── PROCEDURE_1M_GENERATION.md   # Detailed 1M generation procedure & validation spec
└── LICENSE                      # Apache-2.0
```

---

##  Data Validation

The generator ships with **9 automated statistical checks** (run with `--validate`):

row count, age distribution, severity distribution, readmission rate (~16%), fraud upcoding rate (~4%), HEDIS HbA1c screening (100% diabetic cohort), HEDIS poor-control rate, staffing→incident correlation, and severity→LOS monotonicity.

The dataset spans **5 linked domains** — Clinical, Operational, Financial, HR, and Supply Chain — with 92 columns per encounter and preserved cross-domain correlations.

---
by Eng.Hasnaa Ahmed
## 📄 License

Apache-2.0 — see [LICENSE](LICENSE).
