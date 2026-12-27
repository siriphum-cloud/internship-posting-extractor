"""After: rules + structured output + validator + retry, on the dev set.

Keep it next to baseline.py, data.xlsx and baseline_dev.json, then run:
    py after.py
"""
import getpass
import json
import os
import re
import time

import pandas as pd
from google import genai

from baseline import FIELDS, MODEL, norm, parse_json, scrub, skill_set

PROMPT = """Extract information from this internship posting.

Rules:
- company: the name as written, without "บริษัท", "จำกัด", "Co., Ltd.".
- role_title: as written, keeping "Intern" or "Co-op"; drop a bracketed abbreviation.
- skills: programming languages and tools named anywhere count.
- Every other skill (soft, analytics, language) counts only if the posting states it
  as something the applicant should have. Do not infer it from job duties,
  interests or degree majors.
- allowance: only money for interns. A full-time salary does not count; use null.
- location: province in English. Use null when the posting does not say.

Posting:
{text}
"""


def schema(skills):
    def nullable(kind):
        return {"type": [kind, "null"]}

    properties = {
        "company": nullable("string"),
        "role_title": nullable("string"),
        "skills": {"type": "array", "items": {"type": "string", "enum": skills}},
        "allowance_min_thb": nullable("integer"),
        "allowance_max_thb": nullable("integer"),
        "allowance_period": nullable("string"),
        "location": nullable("string"),
    }
    return {"type": "object", "properties": properties, "required": list(properties)}


def validate(data, skills):
    """Return a list of problems; an empty list means the record is valid."""
    if data is None:
        return ["reply is not a JSON object"]
    errors = [f"missing key {k}" for k in FIELDS + ["skills"] if k not in data]
    if any(s not in skills for s in data.get("skills") or []):
        errors.append("skill not in the allowed list")
    low, high = data.get("allowance_min_thb"), data.get("allowance_max_thb")
    if (low is None) != (high is None):
        errors.append("give both allowance_min_thb and allowance_max_thb, or neither")
    elif low is not None and low > high:
        errors.append("allowance_min_thb is larger than allowance_max_thb")
    if data.get("allowance_period") not in (None, "day", "month"):
        errors.append('allowance_period must be "day", "month" or null')
    elif (low is None) != (data.get("allowance_period") is None):
        errors.append("allowance_period must be set exactly when an amount is set")
    return errors


def clean_name(value):
    """Scoring only: ignore legal words around a company name."""
    value = norm(value)
    if value is None:
        return None
    value = re.sub(r"บริษัท|จำกัด|\(มหาชน\)|company limited|co\.,? ?ltd\.?", "", value)
    return " ".join(value.split())


def score(gold_rows, predictions):
    correct = tp = fp = fn = 0
    wrong = {}
    for row, pred in zip(gold_rows, predictions):
        pred = pred or {}
        for field in FIELDS:
            clean = clean_name if field == "company" else norm
            if clean(pred.get(field)) == clean(row[field]):
                correct += 1
            else:
                wrong.setdefault(row["posting_id"], []).append(field)
        want, got = skill_set(row["skills"]), skill_set(pred.get("skills"))
        tp += len(want & got)
        fp += len(got - want)
        fn += len(want - got)
    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0
    return {"field_accuracy": round(100 * correct / (len(gold_rows) * len(FIELDS)), 1),
            "skills_f1": round(100 * f1, 1), "extra": fp, "missed": fn}, wrong


def extract(client, config, text, skills):
    """One call, plus one retry that tells the model what was wrong."""
    prompt, trace = PROMPT.format(text=text), []
    for attempt in (1, 2):
        for api_try in range(4):
            try:
                reply = client.models.generate_content(
                    model=MODEL, contents=prompt, config=config).text or ""
                break
            except Exception as error:
                if api_try == 3:
                    raise
                print("  waiting 40s:", str(error)[:120])
                time.sleep(40)
        data = parse_json(reply)
        errors = validate(data, skills)
        trace.append({"attempt": attempt, "reply": reply, "errors": errors})
        time.sleep(8)
        if not errors:
            break
        prompt += f"\nYour last reply was rejected: {'; '.join(errors)}. Fix it."
    return data, trace


def main():
    raw = pd.read_excel("data.xlsx", sheet_name="golden_raw")
    gold = pd.read_excel("data.xlsx", sheet_name="golden_labels")
    skills = pd.read_excel("data.xlsx", sheet_name="skills_lookup")["skill"].dropna().tolist()
    dev = gold.merge(raw[raw["split"] == "dev"], on="posting_id")
    rows = [row for _, row in dev.iterrows()]

    with open("baseline_dev.json", encoding="utf-8") as f:
        saved = {r["posting_id"]: parse_json(r["reply"]) for r in json.load(f)["results"]}

    key = os.environ.get("GEMINI_API_KEY") or getpass.getpass("Gemini API key: ")
    client = genai.Client(api_key=key)
    config = {"response_mime_type": "application/json", "response_json_schema": schema(skills)}

    predictions, traces, passed = [], {}, 0
    for row in rows:
        data, trace = extract(client, config, scrub(str(row["raw_text"])), skills)
        predictions.append(data)
        traces[row["posting_id"]] = trace
        passed += not trace[-1]["errors"]
        print(row["posting_id"], "attempts:", len(trace), "| errors:", trace[-1]["errors"])

    before, _ = score(rows, [saved.get(row["posting_id"]) for row in rows])
    after, wrong = score(rows, predictions)
    after["schema_pass_rate"] = round(100 * passed / len(rows), 1)

    with open("after_dev.json", "w", encoding="utf-8") as f:
        json.dump({"before": before, "after": after, "wrong_fields": wrong,
                   "predictions": dict(zip(dev["posting_id"], predictions)),
                   "traces": traces}, f, ensure_ascii=False, indent=2)
    print("BEFORE", before)
    print("AFTER ", after)


if __name__ == "__main__":
    main()
