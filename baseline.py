"""Baseline: plain prompt -> Gemini -> score against golden_labels (dev set only).

Put data.xlsx (the Google Sheet downloaded as .xlsx) next to this file, then run:
    py baseline.py
"""
import getpass
import json
import os
import re
import sys
import time

import pandas as pd
from google import genai

MODEL = "gemini-3.5-flash-lite"
FIELDS = ["company", "role_title", "allowance_min_thb",
          "allowance_max_thb", "allowance_period", "location"]

PROMPT = """Extract information from this internship posting.
Reply with JSON only, using these keys:
company, role_title, skills (list), allowance_min_thb, allowance_max_thb,
allowance_period ("day" or "month"), location (province in English).
Use null when the posting does not say.
Choose skills only from this list: {skills}

Posting:
{text}
"""


def scrub(text):
    """Remove emails and Thai phone numbers before sending to the API."""
    text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "[email]", text)
    return re.sub(r"(?<![\d,])0\d{1,2}[- ]?\d{3}[- ]?\d{3,4}(?![\d,])", "[phone]", text)


def norm(value):
    if value is None or (not isinstance(value, (list, dict)) and pd.isna(value)):
        return None
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    value = str(value).strip().lower()
    return None if value in ("", "null") else value


def skill_set(value):
    if isinstance(value, str):
        value = value.split(";")
    if not isinstance(value, list):
        return set()
    return {s for s in (norm(v) for v in value) if s}


def parse_json(reply):
    reply = re.sub(r"^```(json)?|```$", "", reply.strip()).strip()
    try:
        data = json.loads(reply)
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def call(client, prompt):
    for attempt in range(4):
        try:
            return client.models.generate_content(model=MODEL, contents=prompt).text or ""
        except Exception as error:  # rate limit or network: wait and retry
            if attempt == 3:
                sys.exit(f"API error: {error}")
            print("  waiting 40s:", str(error)[:120])
            time.sleep(40)


def main():
    raw = pd.read_excel("data.xlsx", sheet_name="golden_raw")
    gold = pd.read_excel("data.xlsx", sheet_name="golden_labels")
    skills = pd.read_excel("data.xlsx", sheet_name="skills_lookup")["skill"].dropna()
    dev = gold.merge(raw[raw["split"] == "dev"], on="posting_id")

    unchecked = dev[dev["checked"].isna()]["posting_id"].tolist()
    if unchecked:
        print("Warning, not checked yet:", unchecked)

    key = os.environ.get("GEMINI_API_KEY") or getpass.getpass("Gemini API key: ")
    client = genai.Client(api_key=key)

    results, correct, json_ok = [], 0, 0
    tp = fp = fn = 0
    for _, row in dev.iterrows():
        prompt = PROMPT.format(skills=", ".join(skills), text=scrub(str(row["raw_text"])))
        reply = call(client, prompt)
        parsed = parse_json(reply)
        pred = parsed or {}
        json_ok += parsed is not None

        wrong = []
        for field in FIELDS:
            if parsed is not None and norm(pred.get(field)) == norm(row[field]):
                correct += 1
            else:
                wrong.append(f"{field}: got {pred.get(field)!r}, gold {norm(row[field])!r}")

        want, got = skill_set(row["skills"]), skill_set(pred.get("skills"))
        tp += len(want & got)
        fp += len(got - want)
        fn += len(want - got)

        results.append({"posting_id": row["posting_id"], "reply": reply, "wrong_fields": wrong,
                        "extra_skills": sorted(got - want), "missed_skills": sorted(want - got)})
        print(row["posting_id"], "wrong fields:", len(wrong),
              "| extra:", len(got - want), "| missed:", len(want - got))
        time.sleep(8)

    f1 = 2 * tp / (2 * tp + fp + fn) if tp else 0
    summary = {
        "model": MODEL,
        "postings": len(dev),
        "json_pass_rate": round(100 * json_ok / len(dev), 1),
        "field_accuracy": round(100 * correct / (len(dev) * len(FIELDS)), 1),
        "skills_f1": round(100 * f1, 1),
    }
    with open("baseline_dev.json", "w", encoding="utf-8") as f:
        json.dump({"summary": summary, "results": results}, f, ensure_ascii=False, indent=2)
    print(summary)


if __name__ == "__main__":
    main()
