# Zippto Night Owl

Should Zippto expand midnight delivery? This project compares delivery economics across four cities and evaluates a free-delivery experiment.

## Project description

The analysis reconciles 338,205 cleaned order records and answers twelve business questions in SQLite.  
An interactive Streamlit dashboard explores demand, margins and experimental results using screened aggregates.  
Confirmed night deliveries lost ₹193.61 each after store costs, supporting a smaller minimum-basket test in Bengaluru before expansion.

## Evidence

- [Final report](Zippto_Night_Owl_Final_Report.pdf) · Q01–Q12 on pages 6–8, experiment results on page 9 and the one-page CFO memo on page 12.
- [M3 v1.1 SQL solution](sql/12_official_m3_questions_v1_1.sql) · Shared setup followed by twelve numbered SQLite queries.
- [SQLite input schema](sql/schema.sql) · Empty definitions for authorized reproduction.
- [Streamlit application](app.py) · Eight KPI cards and twelve charts across five sections.

## Run the dashboard

Use Python 3.11 from the repository root. Create an environment with `python -m venv .venv`, then activate it with `.\.venv\Scripts\Activate.ps1` in Windows PowerShell or `source .venv/bin/activate` on macOS or Linux.

```sh
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Open the local URL shown in the terminal. The dashboard runs from [summary.json](summary.json) and [filters.json](filters.json). Keep both files unchanged because the app checks their integrity. No database, API credentials or raw data are needed to run it.

Use Reset All for the full pilot. Clear City, Hour and Experiment Group to switch between monthly, weekly and daily trends. Selected dates are grouped to protect small populations. Individual IST hours before 08:00 require the full pilot. The dashboard explains unsupported combinations.

## Interpret the results

Night covers 00:00–04:00 IST, excluding 04:00. The M2 cards use cleaned records including cancellations and separate refunds. M3 uses conflict-free deliveries with confirmed times from 28 Sep 2026, links refunds to the original delivery and charges enabled store-nights even when no orders arrived. Unresolved timestamps may overstate the loss per confirmed delivery.

The experiment compares all assigned customers across all hours, including non-buyers. Contribution fell by ₹8.18 per assigned customer despite a 3.03% rise in orders. The comparison excludes shared store costs and does not isolate the night-only profit effect.

## Reproduce the SQL with authorized data

The repository excludes private input rows and database files. The public aggregates cannot reconstruct those inputs. The report references additional local validation materials that are outside this repository.

1. Start a fresh SQLite session and run [schema.sql](sql/schema.sql). Load the authorized cleaned orders, duplicate extras, stores, rider rates, experiment assignments and cost constants into the six permanent tables. The cost constants are gross_margin_on_goods (0.22), packaging_cost_per_order (7) and night_store_cost_per_store_per_night_inr (2300). Use the column names and types in the schema. Preserve refund signs, conflict flags and confirmed IST timestamps.
2. Populate the temporary `m3_v11_raw_orders` table from the original order ID and creation timestamp columns for Q11 in that same connection.
3. Run the [solution](sql/12_official_m3_questions_v1_1.sql) from the beginning. Keep the shared temporary tables available while executing Q01 through Q12. Q12 returns the group rates. Relative lift equals the free-delivery rate divided by the control rate, minus one, expressed as a percentage.

The public report withholds the confidence intervals and p-values for two secondary purchaser comparisons on page 9. The primary assigned-user intervals remain visible. Page 14 describes the dashboard-only review. The combined review includes the additional report measures.

The SQL uses the original competition definitions. The input schema contains no records. Keep all populated databases and source files outside this repository.
