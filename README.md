# AeroSurrogate-Scikit

Can seven geometric descriptors identify which Windsor body variants deserve the first ten CFD runs? On the geometry stress test, ridge regression found **two of the five lowest-drag designs**, the same count as sorting by frontal area. A ranking can help organize a review. This result does not justify discarding designs or using predicted lift for sign-off.

## Reproduce the corrected baseline

From the repository root with an authenticated Google Colab CLI, run on a standard CPU runtime.

```sh
colab run --timeout 180 validation/windsorml-v2/screening.py
```

The [standalone script](validation/windsorml-v2/screening.py) downloads public data, checks source hashes and split membership, and compares every archived metric within 1e−9 absolute tolerance. A successful replay prints `archived_scores_match` as true and reaches `SCREEN_END`. The logged environment was Python 3.13.18, NumPy 2.4.6, pandas 2.2.3, SciPy 1.16.3 and scikit-learn 1.6.1. New Colab images may differ.

- [Original v2 evaluation](validation/windsorml-v2/benchmark-results.json) includes source hashes, parameters and validation/test scores for each model.
- [Screening replay](validation/windsorml-v2/screening.json) includes shortlisted IDs and rows ordered as run number, CFD drag coefficient, prediction and frontal area.
- [Screening protocol](validation/windsorml-v2/protocol.md) specifies the queue budget, comparisons and tie rule.

## Data and method

The [WindsorML authors](https://arxiv.org/abs/2407.19320) generated the wall-modeled LES simulations. This project learns two time-averaged scalar coefficients from published geometry tables. It uses the common reference area in `force_mom_all.csv`. The inputs include each body's frontal area and six shape parameters. No new CFD fields were generated.

The [v2 correction](https://huggingface.co/datasets/neashton/windsorml/blob/ba7e66955650b2ff0482517f256d84c1eda815e7/splits/v2/README.md) removes six duplicate geometries and five cases without downloadable per-run data, leaving 344 of 355 IDs. Join on run ID and use the pinned manifest. The [geometry split](https://huggingface.co/datasets/neashton/windsorml/blob/ba7e66955650b2ff0482517f256d84c1eda815e7/splits/README.md) holds out unusual surfaces within the Windsor family.

Fit on training rows alone. Select the model and hyperparameters for each target using validation RMSE, then refit each locked candidate on training plus validation. Compare a mean predictor, standardized ridge (α = 0.01, 0.1, 1, 10 or 100) and gradient boosting (100 trees, learning rate 0.05, depth 1–3, seed 42).

| Split (train / validation / test) | Target | Validation choice | Constant RMSE | Selected RMSE | Selected R² |
|---|---|---|---:|---:|---:|
| Full (276 / 33 / 35) | Drag | Ridge α 100 | 0.03406 | 0.02769 | 0.289 |
| Full | Lift | Boosting depth 2 | 0.31258 | 0.25236 | 0.338 |
| Geometry (239 / 34 / 71) | Drag | Ridge α 10 | 0.04538 | 0.03753 | 0.233 |
| Geometry | Lift | Boosting depth 3 | 0.41810 | 0.37036 | 0.028 |

All scores in the table are held-out test results. The constant uses the refit mean. R² uses variation around the test mean. Full-split boosting had lower test drag RMSE (0.02483) than the selected ridge, and geometry ridge had lower lift RMSE (0.36873) than selected boosting. The validation choices stand.

## Does lower error translate into better screening?

After the aggregate evaluation, rank by increasing predicted drag and inspect ten candidates. Count how many of the true five lowest-drag CFD cases appear. The area heuristic ranks by increasing frontal area. Uniform random selection has expected hits of 50 divided by pool size.

| Test pool | Ridge hits | Area hits | Expected random hits | Spearman ρ for ridge | IDs missed by ridge |
|---|---:|---:|---:|---:|---|
| Full | 4/5 | 3/5 | 1.43 | 0.621 | 98 |
| Geometry | 2/5 | 2/5 | 0.70 | 0.590 | 5, 178, 268 |

Both rules included the best design in both pools. Neither checks lift feasibility. Eight test IDs overlap across splits, and ten slots cover different fractions of the pools. Do not pool the results or infer a causal effect of distribution shift. A prospective test needs independent campaigns, customer tolerances, full-solver confirmation, and elapsed time to an approved shortlist.

## Correction to historical claims

The original [analysis](run_complete_analysis.py) used [preprocessing](src/data_processing.py) that fit outlier handling, scaling and supervised feature selection before the train/test split. Training-fold cross-validation also inherited those transformations. Its [CSV](results/model_performance_summary.csv) and [model metadata](models/model_metadata.csv) record gradient boosting R² of 0.201 for drag and 0.503 for lift on 284/71 splits. Those estimates are vulnerable to leakage. The v2 script uses a separate pipeline. Running the legacy scripts will not reproduce this table.

The former README's R² of 0.85+/0.78+, sub-millisecond inference, 1,000× acceleration and production-readiness claims are withdrawn. The [workflow expectations](README_ML_Workflow.md), [historical report](COMPREHENSIVE_RESULTS_REPORT.md) and old plots remain for provenance. No matched timing or engineering acceptance study supports those claims.

Data credit goes to Neil Ashton and collaborators. [WindsorML](https://huggingface.co/datasets/neashton/windsorml) and the included data extracts are under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The replay adds filtering, predictions, rankings and metrics.
