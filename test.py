"""Final exam: baseline prompt vs after2 on the test set, scored the same way.

Needs baseline.py, after2.py and a freshly downloaded data.xlsx in this folder.
    py test.py
"""
import getpass
import json
import os
import sys
import time

import pandas as pd
from google import genai

import after2
from baseline import MODEL, PROMPT, call, parse_json, scrub

OUT = "test_results.json"


def main():
    if os.path.exists(OUT):
        sys.exit(f"{OUT} already exists: the test set has been run. Keep that result.")

    raw = pd.read_excel("data.xlsx", sheet_name="golden_raw")
    gold = pd.read_excel("data.xlsx", sheet_name="golden_labels")
    skills = pd.read_excel("data.xlsx", sheet_name="skills_lookup")["skill"].dropna().tolist()
    test = gold.merge(raw[raw["split"] == "test"], on="posting_id")
    test = test[test["checked"].astype(str).str.lower().str.startswith("ok")]
    rows = [row for _, row in test.iterrows()]
    print("test postings:", len(rows))
    if len(rows) != 18:
        sys.exit("Expected 18. Download data.xlsx again from the Google Sheet.")

    key = os.environ.get("GEMINI_API_KEY") or getpass.getpass("Gemini API key: ")
    client = genai.Client(api_key=key)
    config = {"response_mime_type": "application/json",
              "response_json_schema": after2.schema(skills)}

    before_preds, after_preds, traces, passed = [], [], {}, 0
    for row in rows:
        pid, text = row["posting_id"], scrub(str(row["raw_text"]))
        reply = call(client, PROMPT.format(skills=", ".join(skills), text=text))
        before_preds.append(parse_json(reply))
        time.sleep(8)
        data, trace = after2.extract(client, config, text, skills)
        after_preds.append(data)
        traces[pid] = {"before_reply": reply, "after": trace}
        passed += not trace[-1]["errors"]
        print(pid, "done")

    before, before_wrong = after2.score(rows, before_preds)
    after, after_wrong = after2.score(rows, after_preds)
    before["json_pass_rate"] = round(100 * sum(p is not None for p in before_preds) / len(rows), 1)
    after["schema_pass_rate"] = round(100 * passed / len(rows), 1)

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"model": MODEL, "postings": len(rows), "before": before, "after": after,
                   "before_wrong": before_wrong, "after_wrong": after_wrong,
                   "traces": traces}, f, ensure_ascii=False, indent=2)
    print("BEFORE", before)
    print("AFTER ", after)


if __name__ == "__main__":
    main()
