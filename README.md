# Internship Posting Extractor + Eval Harness

Turns Thai and English internship postings into structured JSON with the Gemini API, and measures how much prompt rules and output constraints improve the result.

## What it extracts

`company`, `role_title`, `skills` (from a fixed list), `allowance_min_thb`, `allowance_max_thb`, `allowance_period` (`day` or `month`), `location`

## How it works

```mermaid
flowchart LR
    A[Raw posting] --> B[Remove emails and phone numbers]
    B --> C[Gemini: rules + JSON schema]
    C --> D{Validator}
    D -- pass --> E[Record]
    D -- fail, retry once --> C
    E --> F[Score against labels]
```

Model: `gemini-3.5-flash-lite`

| Version | What it does |
|---|---|
| `baseline.py` | Plain prompt with the allowed skill list |
| `after.py` | First attempt: stricter rules, JSON schema, validator, one retry |
| `after2.py` | Revised rules (final version) |
| `test.py` | Runs baseline and final version once on the test set |

## Evaluation

- 28 labelled postings: 10 for development, 18 held out for testing.
- Labels were drafted by an AI assistant (Claude) and verified by me.
- Rules were tuned on the development set only.
- **Skills F1:** micro-averaged over all postings.
- **Field accuracy:** exact match on the 6 non-skill fields, ignoring legal words such as "Co., Ltd." in company names.

### Test set (18 postings, single run)

| Metric | Baseline | Final |
|---|---|---|
| Skills F1 | 80.0% | **85.4%** |
| Extra skills | 34 | **19** |
| Missed skills | 9 | 10 |
| Field accuracy | 86.1% | 85.2% |

Format checks: every baseline reply parsed as JSON. The final version also has to pass a stricter validator: 14 of 18 passed on the first try (77.8%) and 17 of 18 after one retry (94.4%).

### Development set (10 postings)

| Metric | Baseline | First attempt | Final |
|---|---|---|---|
| Skills F1 | 82.9% | 82.8% | 89.2% |
| Extra / missed skills | 25 / 1 | 4 / 16 | 13 / 2 |
| Field accuracy | 88.3% | 85.0% | 93.3% |

The first attempt made the rules too strict: the model stopped guessing skills but also dropped real ones.

## Limitations

- Field accuracy did not improve on the test set.
- `role_title` is the weakest field (9 of 18 wrong). Part of this comes from inconsistent labelling of Thai titles, for example whether to keep the word for "intern".
- One posting still failed validation after the retry.
- Small dataset and one test run, so small differences may be noise.
- The same AI assistant helped write the rules and draft the labels, which may bias the scores.
- Most postings state no allowance amount, so those fields are easy to get right.

## Run it

```
pip install google-genai pandas openpyxl
```

Set `GEMINI_API_KEY`, or type it when asked. The scripts read `data.xlsx` with three sheets:

| Sheet | Columns |
|---|---|
| `golden_raw` | `posting_id`, `url`, `split` (`dev` / `test`), `raw_text` |
| `golden_labels` | `posting_id`, the 7 fields above (skills separated by `;`), `checked` |
| `skills_lookup` | `skill` |

```
python baseline.py
python after2.py    # needs baseline_dev.json from the step above
python test.py      # expects 18 checked test postings
```

The posting texts and results are not included because they contain third-party content and contact details.

## Web app

A Streamlit interface: paste a posting and get the structured record.

```
pip install -U streamlit google-genai pandas
python -m streamlit run app.py
```

Paste your Gemini API key in the sidebar. No key is stored in the code.

## Built with

Python, Gemini API, pandas. Code was written with help from Claude; I collected the data, verified the labels and ran the experiments.

![App screenshot](screenshot.png)

