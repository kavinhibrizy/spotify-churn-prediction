# Churn Reliability Lab

**Do not use this model to target individuals.** On 8,000 Spotify-like records, random forest validation AUC reached **0.8823 under an invalid split**. Valid protocols scored close to chance. The holdout comparison also failed to establish an improvement over a simple baseline.

The data contains ten potential predictors, an identifier and a churn label. The source, observation dates and label definition are unverified. The full sample has 2,071 churners (25.8875%). No individual predictions or recommendations appear in the app.

## Four questions to try

1. **Can a model miss every churner and still score 74% accuracy?** In Explore, choose **Default · 0.50**, then **Try 0.26**. Select **False alarm** to highlight the retained listeners who cross the cutoff.
2. **Where did the high score come from?** Select the Leakage chart on Overview. Compare the invalid before-CV result with training-only sampling. Pick any fold to see which observations were scored.
3. **What changes when a group is selected?** In Evidence, break down by Market, filter to Premium and choose a market. **Open in Cohorts** carries both filters over. The holdout estimates stay fixed.
4. **Can a model estimate the right total while ranking poorly?** In Predict, try both models on 1,000 Free listeners. Switch to Score bands to see whether observed churn rises with predicted risk.

## Run the interactive report

Use Python 3.12 from the repository root. The saved audit is ready to inspect. The dark interface uses a locally bundled [DM Sans](static/DM-Sans-LICENSE.txt) font and a 3D record player rendered in Canvas. Each disc represents one validation fold.

```bash
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
# On Linux or macOS use source .venv/bin/activate
python -m pip install -r requirements-app.txt
python -m streamlit run app.py
```

- **Overview** opens with three clickable charts. Open the model evidence, inspect the invalid split or compare illustrative costs. The policy chart follows changes to the assumptions. Reset here restores all views.
- **Predict** compares two fitted models and the training prevalence. Choose a segment, drag its share or change the audience size. Select a row in the observed comparison to load the segment. Download the three scenarios as CSV.
- **Explore** starts with a question. Can a model reach 74% accuracy and still miss every churner? Drag the score cutoff, select a cell of the confusion matrix or click a point on the ROC or precision–recall curve. Try **Default · 0.50**, **Try 0.26** and **Notebook · 0.01**. The metrics and counts change together.
  - **Features** compares five numeric distributions by subscription plan. Choose any bin for exact counts and the churn rate within that bin. Each bar uses its own outcome group as the denominator. Edges stay fixed across plans.
  - **Models** compares five archived estimators across six metrics. Select a row to inspect training and validation AUC and the fold standard deviation. The results come from the saved table for two repeats of five-fold cross-validation.
  - **Notebook** opens twelve original charts with the Python that produced each figure. Use the chart picker or arrows, zoom the image and expand the code. The app reads saved outputs without executing notebook cells.
- **Leakage** lets you load a protocol from the track list, drag the records horizontally or press **Play folds** to step through the five saved scores. The playback is visual and silent. Focus the record stack and use the arrow keys or Home to return to the mean. The invalid protocol uses a different population, so changing tracks resets the fold selection. Hover over a marker or use Tab to inspect it. Expand **Show fold details** to see validation counts, means, population standard deviations and a full-precision CSV.
- **Evidence** compares a logistic regression with three baselines. Switch the interval chart between ROC-AUC and improvements in average precision or Brier loss. Group by Plan, Market or Device and filter a second dimension. Download the selected breakdown, including its filter and data hash. The holdout estimates stay fixed.
- **Costs** compares three hypothetical contact policies. Try equal costs, costly misses or costly outreach. Edit prevalence, coverage and error costs, then use **Reset assumptions** to restore the defaults. Choices persist across views within a session.
- **Cohorts** shows churn rates by plan, market or device with Wilson intervals. Choose a bar or a market × plan cell, combine the category buttons and adjust age or skip rate. Download the selected rows as CSV. The chart keeps alternatives visible on the dimension being compared. The matrix applies device, age and skip filters so you can switch markets and plans directly.

Streamlit validates the inputs and builds a shared v2 component. The six views update in the browser. Tab changes preserve selections until reset or reload. Use Tab to focus charts, arrow keys to change thresholds and coverage, and Enter or Space to select a fold or group.

**Data scope.** The cohort explorer sends six columns from the public CSV to the browser for local filtering and download. These are country, subscription type, device type, age, skip rate and observed churn. It excludes user IDs and individual prediction scores. Keep this deployment limited to public demonstration data.

The dashboard reads the CSV, the schema v4 audit and archived notebook outputs. It verifies the SHA-256 digest after normalizing CRLF to LF and checks the recorded counts and metrics. Missing, inconsistent or stale evidence stops the report. Model fitting, resampling and bootstrapping run only in the offline audit. The app never loads the serialized model.

To create an offline copy with the same six public data columns, use `python export_html.py churn-demo.html` and open the new file in a browser. No server or external font request is needed to view the export.

## Predict a group total

Both pipelines fit only on 6,400 development rows. The offline audit sums probabilities on the same 1,600 previously used holdout rows. The forest here has 120 trees and uses the original class balance. It is separate from the archived notebook comparison. No model is retrained during an interaction.

| Method | Expected churners | Observed churners | ROC-AUC | Brier loss |
|---|---:|---:|---:|---:|
| Training prevalence | 414.25 | 414 | 0.5000 | 0.1918 |
| Logistic regression | 413.65 | 414 | 0.4965 | 0.1927 |
| Random forest | 433.58 | 414 | 0.5379 | 0.1952 |

Logistic regression closely matches the overall number yet ranks near chance. Random forest has the highest point estimate for AUC here, but its Brier loss is worse than the constant benchmark. A single reused sample cannot establish a model winner.

For a simulated audience of size N and selected share w, the estimate is `N × (w × selected mean score + (1 − w) × remaining mean score)`. The remaining listeners retain their observed mix. Observed comparison rows always show the original counts. Score bands are model-specific holdout quantiles with ties kept together. Their membership can differ between models. Wilson intervals apply to observed rates only. The estimates have no calendar horizon and should not guide individual targeting.

Every Free listener in the full CSV has positive weekly ad exposure, while the other plans report zero. The weekly ad breakdown therefore compares only Free listeners, including 396 in the holdout. These are associations, with small samples in several bands. They cannot establish the effect of changing ad exposure.

## Replay the decision threshold

The offline audit calculates aggregate true and false positives at 1,001 cutoffs from 0 to 1. A score equal to the cutoff counts as positive. The histogram is zoomed to the range containing the predictions. The slider spans the full interval. Selecting a matrix cell highlights the matching counts, including the part of a bin split by the cutoff. The curve traces use that same grid. AUC and average precision use unrounded scores.

| Cutoff | Detected | False alarms | Missed | Correctly retained | Accuracy | Recall |
|---:|---:|---:|---:|---:|---:|---:|
| 0.010 | 414 | 1,186 | 0 | 0 | 25.9% | 100% |
| 0.260 | 195 | 544 | 219 | 642 | 52.3% | 47.1% |
| 0.500 | 0 | 0 | 414 | 1,186 | 74.1% | 0% |

At 0.500 precision is undefined because there are no positive predictions. The app shows a dash. The notebook used a zero-division fallback of zero. These cutoffs illustrate the trade-off on a reused sample. Evaluating a selected policy requires new observations.

## How the split changes the evaluation

The audit reserves 1,600 original rows before fitting. It compares three protocols with a 120-tree random forest, five stratified folds and a development sample of 6,400 rows including 1,657 churners.

| Protocol | Validation population across folds | Mean ROC-AUC | Fold SD |
|---|---|---:|---:|
| No resampling · Valid | 6,400 original rows | 0.4973 | 0.0194 |
| Inside fold · Valid | 6,400 original rows | 0.4972 | 0.0061 |
| Before CV · Invalid | 9,486 rows including synthetic examples | 0.8823 | 0.0059 |

The valid protocols fit preprocessing on the training portion of each fold. The second protocol also interpolates training examples with five minority-class neighbors. This teaching implementation allows fractional values in one-hot columns.

The invalid protocol fits preprocessing and interpolates before splitting the development set. Training and validation can then share source observations. The validation population also becomes artificially balanced, with 4,743 positives. Its fold numbers cannot be paired with the valid folds. These changes prevent attributing the entire score gap to any single step. Fold SD describes dispersion across all five scores (ddof = 0).

## Holdout evidence

The audit refits the archived logistic regression configuration (C = 10, liblinear) on the development set. Earlier work used the same holdout of 1,600 rows, including 414 churners (25.875%). External validation is still needed.

| Metric | Model | Baseline | Improvement | 95% interval for improvement |
|---|---:|---:|---:|---:|
| ROC-AUC | 0.4965 | 0.5000 | −0.0035 | [−0.0328, +0.0299] |
| Average precision | 0.2535 | 0.25875 | −0.0052 | [−0.0214, +0.0197] |
| Brier loss | 0.1927 | 0.1918 | −0.0009 | [−0.0019, +0.0003] |

Positive differences favor the model. For ROC-AUC the baseline is chance. For average precision the baseline is the prevalence in each draw. Lower Brier loss is better, so improvement is the loss of the fixed training prior minus model loss. All three point estimates are worse and every interval includes zero. **Improvement not established.**

The 95% ROC-AUC interval is **[0.467, 0.530]**. All intervals use the same 1,000 test-row bootstrap draws (seed 42, percentile method) for one fitted model. They exclude uncertainty from model fitting and future populations.

The group charts use 95% Wilson intervals over the selected rows with a fixed full-CSV reference line. A group gets a small-sample flag for fewer than 100 rows, 10 churners or 10 non-churners. These comparisons are descriptive. Group differences cannot establish causality.

## Hypothetical costs

With prevalence p, random coverage q, missed-churn cost M and unnecessary-contact cost U, the table gives expected classification costs per user.

| Policy | Formula | Default cost before rounding |
|---|---|---:|
| Contact nobody | pM | 1.29375 |
| Random contact | (1 − q)pM + q(1 − p)U | 1.18325 |
| Contact everyone | (1 − p)U | 0.74125 |

The defaults are p = 0.25875, q = 20%, M = 5 and U = 1. All three costs coincide at p = U / (M + U) when the denominator is positive. Two zero costs tie at every prevalence. The example assumes correct contacts cost nothing and contact leaves churn unchanged. A controlled experiment would be necessary to measure retention effects.

## Reproduce and test

```bash
python -m pip install -r requirements-dev.txt
python -m playwright install chromium --only-shell
python leakage_audit.py
python -m pytest -q
```

On Linux systems that need browser libraries, use `python -m playwright install --with-deps chromium --only-shell`. To use a locally installed Chromium, set `CHROMIUM_PATH` to its executable. CI uses Python 3.12. Tests rerun the audit, verify the recorded estimates within 1e-12 and exercise the controls and downloads at 1440 × 900 and 390 × 844.

| Path | Purpose |
|---|---|
| `app.py`, `lab/dashboard.py`, `lab/views/` | Streamlit entry point, component data and view generation |
| `assets/study.html`, `assets/study.js`, `assets/cohorts.js` | Navigation, linked charts, cohort filtering and exports |
| `lab/evidence.py`, `lab/calculations.py` | Data validation, interval and policy calculations, exports |
| `lab/predictions.py`, `assets/predict.js` | Offline scoring summaries, interactive group simulation and CSV export |
| `export_html.py` | Build a portable single-file demo from the same controls and evidence |
| `leakage_audit.py`, `audit_results.json` | Offline experiment and versioned evidence |
| `spotify_churn_dataset.csv` | Source data |
| `.streamlit/config.toml`, `assets/app.css` | Theme and responsive layout |
| `assets/explore.html`, `assets/explore.css`, `assets/explore.js` | Linked threshold charts, feature distributions, model comparison and notebook gallery |
| `assets/deck.html`, `assets/deck.css`, `assets/deck.js` | Validation player with draggable records and keyboard controls |
| `tests/` | Calculation, integrity, Streamlit and browser checks |

## Archived notebook evidence

[The archived notebook](spotify_churn_improved.ipynb) reports AUC 0.496 with its own 95% interval [0.464, 0.527]. Its 100-permutation label-shuffle test gives p = 0.188. Failure to reject the null leaves the possibility of a weak signal open. The historical invalid result around 0.82 comes from an earlier experiment and is separate from this audit.

[Model comparison](assets/model-comparison.png) · [Label shuffle](assets/null-test.png) · [ROC and precision–recall](assets/roc-pr-curves.png) · [Historical costs](assets/threshold-cost.png)

The optional `requirements.txt` includes the app pins and notebook dependencies. The historical artifact is stored at `models/churn_pipeline.joblib`.

## Next research step

Define a prospective churn horizon. Collect tenure, recency, payment failures and engagement observed before prediction. Pre-register ranking, calibration and utility criteria, then evaluate on a later, untouched sample.
