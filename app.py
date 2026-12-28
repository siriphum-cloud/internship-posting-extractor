"""Web UI for the extractor. Keep it next to after2.py and baseline.py, then run:
    py -m streamlit run app.py
"""
import html
import json
import os
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from google import genai

import after2
from baseline import scrub

SKILLS = [
    "SQL", "Python", "R", "VBA", "SAS", "Excel", "Google Sheets", "Power BI", "Tableau",
    "Looker Studio", "Bloomberg", "Cloud (AWS/GCP/Azure)", "Git", "Spark", "Statistics",
    "Data Visualization", "Data Cleaning", "Machine Learning", "ETL / Data Pipeline",
    "A/B Testing", "Financial Modeling", "Valuation", "Accounting", "Risk Management",
    "Financial Markets", "English", "Chinese", "Japanese", "Communication", "Presentation",
    "Problem Solving", "Teamwork", "Attention to Detail", "Business Understanding",
    "Time Management", "Deep Learning", "LLM / GenAI", "Computer Vision",
    "Time Series Forecasting", "Microsoft Office", "Power Query / Power Automate", "GIS",
]

BASELINE = "Baseline"
FINAL = "Final"
RUN_ORDER = [BASELINE, FINAL]

# Keeps the sidebar summary working if test_results.json is moved away.
FALLBACK_RESULTS = {
    "model": "gemini-3.5-flash-lite",
    "postings": 18,
    "before": {"field_accuracy": 86.1, "skills_f1": 80.0, "extra": 34, "missed": 9},
    "after": {"field_accuracy": 85.2, "skills_f1": 85.4, "extra": 19, "missed": 10},
}

STYLES = """<style>
.ipe-hero {
  position: relative;
  overflow: hidden;
  margin: 2px 0 6px;
  padding: clamp(22px, 3vw, 30px) clamp(20px, 3vw, 34px);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 20px;
  color: #F8FAFC;
  background:
    radial-gradient(720px 260px at 98% -30%, rgba(96, 165, 250, 0.42), transparent 65%),
    radial-gradient(460px 230px at 2% 125%, rgba(217, 119, 6, 0.22), transparent 68%),
    linear-gradient(132deg, #09162F 0%, #122B60 55%, #1E40AF 100%);
  box-shadow: 0 22px 44px -32px rgba(15, 23, 42, 0.7);
}
.ipe-hero::before {
  content: "";
  position: absolute;
  inset: 0;
  opacity: 0.14;
  background-image:
    linear-gradient(rgba(255, 255, 255, 0.22) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255, 255, 255, 0.22) 1px, transparent 1px);
  background-size: 42px 42px;
  mask-image: linear-gradient(100deg, rgba(0, 0, 0, 0.15) 10%, #000 85%);
  -webkit-mask-image: linear-gradient(100deg, rgba(0, 0, 0, 0.15) 10%, #000 85%);
  pointer-events: none;
}
.ipe-hero > * {
  position: relative;
  z-index: 1;
}
.ipe-hero__top {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
}
.ipe-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  color: #BFDBFE;
  font-family: "Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.72rem;
  font-weight: 500;
  letter-spacing: 0.13em;
  text-transform: uppercase;
}
.ipe-eyebrow__dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #FBBF24;
  box-shadow: 0 0 0 4px rgba(251, 191, 36, 0.16);
}
.ipe-model {
  padding: 5px 10px;
  border: 1px solid rgba(191, 219, 254, 0.24);
  border-radius: 999px;
  background: rgba(9, 22, 47, 0.35);
  color: #DBEAFE;
  font-family: "Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.72rem;
  font-weight: 500;
  line-height: 1.4;
}
.ipe-hero h1 {
  margin: 12px 0 8px;
  padding: 0;
  color: #FFFFFF;
  font-family: inherit;
  font-size: clamp(1.65rem, 2.5vw, 2.2rem);
  font-weight: 700;
  line-height: 1.2;
  letter-spacing: -0.022em;
}
.ipe-hero p {
  max-width: 62ch;
  margin: 0;
  color: #DBEAFE;
  font-size: 0.98rem;
  line-height: 1.65;
}
.ipe-hero__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 16px;
}
.ipe-pill {
  display: inline-flex;
  align-items: center;
  padding: 5px 11px;
  border: 1px solid rgba(191, 219, 254, 0.26);
  border-radius: 999px;
  background: rgba(9, 22, 47, 0.3);
  color: #E0EAFF;
  font-size: 0.78rem;
  font-weight: 500;
  line-height: 1.35;
}
.ipe-steps {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 8px;
  margin: 18px 0 0;
  padding: 12px 0 0;
  border-top: 1px solid rgba(191, 219, 254, 0.16);
  list-style: none;
}
.ipe-step {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  min-width: 0;
}
.ipe-step__num {
  flex: 0 0 auto;
  padding: 3px 6px;
  border: 1px solid rgba(252, 211, 77, 0.32);
  border-radius: 7px;
  background: rgba(217, 119, 6, 0.16);
  color: #FCD34D;
  font-family: "Fira Code", ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.68rem;
  font-weight: 600;
  letter-spacing: 0.04em;
  line-height: 1.4;
}
.ipe-step__text {
  min-width: 0;
  display: flex;
  flex-direction: column;
  line-height: 1.35;
}
.ipe-step__text strong {
  color: #F8FAFC;
  font-size: 0.82rem;
  font-weight: 600;
}
.ipe-step__text small {
  margin-top: 1px;
  color: #BFDBFE;
  font-size: 0.72rem;
  line-height: 1.45;
}

.ipe-side-brand {
  display: flex;
  align-items: center;
  gap: 11px;
  margin: 0 0 8px;
}
.ipe-side-brand__mark {
  flex: 0 0 38px;
  width: 38px;
  height: 38px;
  box-sizing: border-box;
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 3px;
  padding-bottom: 9px;
  border-radius: 11px;
  background: linear-gradient(135deg, #1E40AF, #3B82F6);
  box-shadow: 0 10px 18px -12px rgba(30, 64, 175, 0.9);
}
.ipe-bar {
  display: block;
  width: 4px;
  border-radius: 2px;
  background: #FFFFFF;
}
.ipe-bar:nth-child(1) { height: 8px; opacity: 0.82; }
.ipe-bar:nth-child(2) { height: 14px; opacity: 0.92; }
.ipe-bar:nth-child(3) { height: 20px; }
.ipe-side-brand__text {
  min-width: 0;
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}
.ipe-side-brand__text strong {
  font-size: 0.96rem;
  font-weight: 700;
  letter-spacing: -0.01em;
}
.ipe-side-brand__text small {
  font-size: 0.75rem;
  opacity: 0.7;
}

.ipe-icon {
  font-family: "Material Symbols Rounded";
  font-weight: normal;
  font-style: normal;
  font-size: 26px;
  line-height: 1;
  letter-spacing: normal;
  text-transform: none;
  display: inline-block;
  white-space: nowrap;
  word-wrap: normal;
  direction: ltr;
  -webkit-font-feature-settings: "liga";
  -webkit-font-smoothing: antialiased;
  font-variation-settings: "FILL" 0, "wght" 400, "GRAD" 0, "opsz" 24;
}
.ipe-field-value {
  margin-top: 2px;
  color: inherit;
  font-size: 1.06rem;
  font-weight: 600;
  line-height: 1.45;
  overflow-wrap: anywhere;
}
.ipe-chip-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 2px 0 4px;
}
.ipe-chip {
  display: inline-flex;
  align-items: center;
  padding: 5px 11px;
  border: 1px solid rgba(59, 130, 246, 0.38);
  border-radius: 999px;
  background: rgba(59, 130, 246, 0.12);
  color: inherit;
  font-size: 0.82rem;
  font-weight: 500;
  line-height: 1.35;
}
.ipe-empty {
  min-height: 300px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 24px 14px 22px;
  text-align: center;
}
.ipe-empty__icon {
  width: 52px;
  height: 52px;
  display: grid;
  place-items: center;
  margin-bottom: 14px;
  border: 1px solid rgba(59, 130, 246, 0.32);
  border-radius: 16px;
  background: rgba(59, 130, 246, 0.12);
}
.ipe-empty__title {
  margin-bottom: 6px;
  font-size: 1.02rem;
  font-weight: 600;
}
.ipe-empty__copy {
  max-width: 42ch;
  margin: 0;
  font-size: 0.86rem;
  line-height: 1.6;
  opacity: 0.74;
}
</style>"""

EMPTY_STATE = """
<div class="ipe-empty">
  <div class="ipe-empty__icon" aria-hidden="true">
    <span class="ipe-icon" translate="no">description</span>
  </div>
  <div class="ipe-empty__title">Your structured record will appear here</div>
  <p class="ipe-empty__copy">Paste a posting, then select <strong>Extract structured data</strong>.
  Company, role, allowance, location, and skills will appear here as a validated record.</p>
</div>
"""


def load_test_results():
    """Read the saved held-out evaluation next to this file, if it exists."""
    path = Path(__file__).with_name("test_results.json")
    try:
        with path.open(encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError):
        return None


def signed(value, digits=0):
    """Format a delta with an explicit plus or minus sign."""
    if digits == 0:
        return f"{int(round(value)):+d}"
    return f"{round(value, digits):+.{digits}f}"


def skill_delta(value):
    """Format a change in the number of skill errors."""
    value = int(round(value))
    return f"{value:+d} skill" if abs(value) == 1 else f"{value:+d} skills"


def better_run(before, after, higher_is_better=True):
    if after == before:
        return "Tie"
    if higher_is_better:
        return FINAL if after > before else BASELINE
    return FINAL if after < before else BASELINE


def comparison_chart(data, category_order, axis_title, label_format, x_max, x_values,
                     run_colors, text_color, tooltip_title, tooltip_format):
    """Build a grouped horizontal bar chart for baseline vs final."""
    base = alt.Chart(data).encode(
        y=alt.Y(
            "metric:N",
            title=None,
            sort=category_order,
            axis=alt.Axis(labelLimit=160, labelPadding=8, ticks=False, domain=False,
                          labelFontSize=12),
        ),
        x=alt.X(
            "value:Q",
            title=axis_title,
            scale=alt.Scale(domain=[0, x_max], nice=False, clamp=True),
            axis=alt.Axis(values=x_values, format="d", grid=True, domain=False, ticks=False,
                          labelFontSize=11),
        ),
        yOffset=alt.YOffset("run:N", sort=RUN_ORDER),
        color=alt.Color(
            "run:N",
            title=None,
            scale=alt.Scale(domain=RUN_ORDER, range=run_colors),
            legend=alt.Legend(orient="top", title=None, direction="horizontal",
                              symbolType="square", symbolSize=110, labelFontSize=12,
                              padding=6, offset=4),
        ),
        tooltip=[
            alt.Tooltip("metric:N", title="Metric"),
            alt.Tooltip("run:N", title="Run"),
            alt.Tooltip("value:Q", title=tooltip_title, format=tooltip_format),
        ],
    )
    bars = base.mark_bar(cornerRadius=4, size=16)
    labels = base.mark_text(
        align="left", baseline="middle", dx=5, fontSize=11, fontWeight=600, color=text_color
    ).encode(text=alt.Text("value:Q", format=label_format))
    return (bars + labels).properties(height=220)


def field_card(column, icon, title, value):
    with column:
        with st.container(border=True, height="stretch"):
            st.caption(f":material/{icon}: {title}")
            st.markdown(
                f'<div class="ipe-field-value">{html.escape(str(value or "Not stated"))}</div>',
                unsafe_allow_html=True,
            )


st.set_page_config(
    page_title="Internship posting extractor",
    page_icon=":material/search:",
    layout="wide",
)

raw_eval = load_test_results()
eval_data = raw_eval if raw_eval and "before" in raw_eval and "after" in raw_eval else None
summary = eval_data or FALLBACK_RESULTS
before, after = summary["before"], summary["after"]
postings = int(summary.get("postings") or 18)
model = str(summary.get("model") or "gemini-3.5-flash-lite")

st.html(STYLES)
st.html(f"""
<section class="ipe-hero" aria-labelledby="ipe-hero-title">
  <div class="ipe-hero__top">
    <span class="ipe-eyebrow"><span class="ipe-eyebrow__dot"></span>Extraction workspace</span>
    <span class="ipe-model">Model · {html.escape(model)}</span>
  </div>
  <h1 id="ipe-hero-title">Internship posting extractor</h1>
  <p>Paste a Thai or English internship posting and get a structured, validated record in seconds.</p>
  <div class="ipe-hero__meta">
    <span class="ipe-pill">Thai + English</span>
    <span class="ipe-pill">7 structured fields</span>
    <span class="ipe-pill">Schema + rule validation</span>
  </div>
  <ol class="ipe-steps" aria-label="Extraction pipeline">
    <li class="ipe-step">
      <span class="ipe-step__num">01</span>
      <span class="ipe-step__text"><strong>Paste</strong><small>Emails and phone numbers removed</small></span>
    </li>
    <li class="ipe-step">
      <span class="ipe-step__num">02</span>
      <span class="ipe-step__text"><strong>Extract</strong><small>Rules and JSON schema</small></span>
    </li>
    <li class="ipe-step">
      <span class="ipe-step__num">03</span>
      <span class="ipe-step__text"><strong>Validate</strong><small>Automatic retry on errors</small></span>
    </li>
  </ol>
</section>
""")

with st.sidebar:
    st.html("""
    <div class="ipe-side-brand">
      <span class="ipe-side-brand__mark" aria-hidden="true">
        <span class="ipe-bar"></span><span class="ipe-bar"></span><span class="ipe-bar"></span>
      </span>
      <span class="ipe-side-brand__text">
        <strong>Posting extractor</strong>
        <small>Extraction workspace</small>
      </span>
    </div>
    """)

    st.markdown("**Setup**")
    env_key = os.environ.get("GEMINI_API_KEY")
    if env_key:
        key = env_key
        st.caption("Using `GEMINI_API_KEY` from the environment.")
    else:
        key = st.text_input(
            "Gemini API key",
            type="password",
            key="gemini_api_key",
            placeholder="Paste your Gemini API key",
            help="Used only for extraction requests in this session.",
        )
        st.caption("Or set `GEMINI_API_KEY` before launching.")

    st.space("medium")
    st.markdown("**Held-out test results**")
    st.caption(f"{postings} held-out postings · single run")
    st.metric(
        "Skills F1",
        f"{after['skills_f1']:.1f}%",
        f"{signed(after['skills_f1'] - before['skills_f1'], 1)} pts vs baseline",
        border=True,
    )
    st.metric(
        "Field accuracy",
        f"{after['field_accuracy']:.1f}%",
        f"{signed(after['field_accuracy'] - before['field_accuracy'], 1)} pts vs baseline",
        border=True,
    )
    st.metric(
        "Extra skills",
        f"{int(after['extra'])}",
        f"{signed(after['extra'] - before['extra'])} vs baseline",
        delta_color="inverse",
        border=True,
    )

left, right = st.columns([1.05, 1], gap="medium")

with left:
    with st.container(border=True):
        st.header("Paste a posting", icon=":material/content_paste:", anchor=False)
        st.caption("Thai or English text. Emails and phone numbers are removed before extraction.")
        posting = st.text_area(
            "Posting text",
            height=280,
            placeholder="วางประกาศฝึกงานที่นี่...",
            label_visibility="collapsed",
            key="posting_text",
        )
        extract_clicked = st.button(
            "Extract structured data",
            type="primary",
            icon=":material/auto_awesome:",
            width="stretch",
            key="extract_button",
        )

        input_error = request_error = None
        data, trace, extracted = None, [], False
        if extract_clicked:
            if not key or not (posting or "").strip():
                input_error = "Add your API key in the sidebar and paste a posting."
            else:
                try:
                    client = genai.Client(api_key=key)
                    config = {
                        "response_mime_type": "application/json",
                        "response_json_schema": after2.schema(SKILLS),
                    }
                    with st.spinner("Reading the posting..."):
                        data, trace = after2.extract(client, config, scrub(posting), SKILLS)
                    extracted = True
                except Exception as error:
                    request_error = f"Request failed: {error}"

        if input_error:
            st.warning(input_error, icon=":material/warning:")
        elif request_error:
            st.error(request_error, icon=":material/error:")

with right:
    with st.container(border=True, height="stretch"):
        st.header("Structured record", icon=":material/fact_check:", anchor=False)
        if extracted:
            errors = trace[-1]["errors"] if trace else None
            if errors:
                st.error("The record did not pass validation: " + "; ".join(errors),
                         icon=":material/error:")
            elif errors is not None:
                st.success(f"Passed validation (attempts: {len(trace)}).",
                           icon=":material/verified:")
            if data:
                row1 = st.columns(2, gap="small")
                row2 = st.columns(2, gap="small")
                low = data.get("allowance_min_thb")
                high = data.get("allowance_max_thb")
                pay = None
                if low is not None:
                    amount = f"{low:,}" if low == high else f"{low:,}–{high or low:,}"
                    pay = f"{amount} THB / {data.get('allowance_period') or '?'}"
                cards = [
                    (row1[0], "business", "Company", data.get("company")),
                    (row1[1], "work", "Role", data.get("role_title")),
                    (row2[0], "payments", "Allowance", pay),
                    (row2[1], "location_on", "Location", data.get("location")),
                ]
                for column, icon, title, value in cards:
                    field_card(column, icon, title, value)

                skills = data.get("skills") or []
                st.markdown(f"**Skills** ({len(skills)})")
                if skills:
                    chips = "".join(
                        f'<span class="ipe-chip">{html.escape(str(skill))}</span>'
                        for skill in skills
                    )
                    st.html(f'<div class="ipe-chip-row">{chips}</div>')
                else:
                    st.caption("Not stated")
                with st.expander("JSON", icon=":material/code:"):
                    st.json(data)
            else:
                st.caption("No structured record was returned.")
        else:
            st.html(EMPTY_STATE)
        st.caption("AI output can be wrong. Check it against the posting.")

st.space("large")
st.header("Model evaluation", icon=":material/monitoring:", anchor=False)
if summary:
    st.caption(
        f"Baseline vs final on {postings} held-out postings · single run · `{model}`"
    )

    b_f1, a_f1 = float(before["skills_f1"]), float(after["skills_f1"])
    b_acc, a_acc = float(before["field_accuracy"]), float(after["field_accuracy"])
    b_extra, a_extra = int(before["extra"]), int(after["extra"])
    b_missed, a_missed = int(before["missed"]), int(after["missed"])
    is_dark = getattr(st.context.theme, "type", None) == "dark"
    label_color = "#CBD5E1" if is_dark else "#334155"
    run_colors = ["#94A3B8", "#60A5FA"] if is_dark else ["#64748B", "#1E40AF"]

    quality_df = pd.DataFrame([
        {"metric": "Skills F1", "run": BASELINE, "value": b_f1},
        {"metric": "Skills F1", "run": FINAL, "value": a_f1},
        {"metric": "Field accuracy", "run": BASELINE, "value": b_acc},
        {"metric": "Field accuracy", "run": FINAL, "value": a_acc},
    ])
    error_df = pd.DataFrame([
        {"metric": "Extra skills", "run": BASELINE, "value": b_extra},
        {"metric": "Extra skills", "run": FINAL, "value": a_extra},
        {"metric": "Missed skills", "run": BASELINE, "value": b_missed},
        {"metric": "Missed skills", "run": FINAL, "value": a_missed},
    ])
    error_max = max(b_extra, a_extra, b_missed, a_missed)
    error_ceiling = max(10, 10 * ((error_max + 9) // 10))
    error_step = max(1, error_ceiling // 4)
    error_ticks = list(range(0, error_ceiling + 1, error_step))

    quality_chart = comparison_chart(
        quality_df,
        ["Skills F1", "Field accuracy"],
        "Score (%)",
        ".1f",
        100,
        [0, 20, 40, 60, 80, 100],
        run_colors,
        label_color,
        "Score (%)",
        ".1f",
    )
    error_chart = comparison_chart(
        error_df,
        ["Extra skills", "Missed skills"],
        "Errors (count)",
        "d",
        error_ceiling,
        error_ticks,
        run_colors,
        label_color,
        "Count",
        "d",
    )

    chart_col, error_col = st.columns([1.15, 1], gap="medium")
    with chart_col:
        with st.container(border=True, height="stretch"):
            st.subheader("Quality scores", anchor=False)
            st.caption("Higher is better · scores out of 100")
            st.altair_chart(
                quality_chart,
                width="stretch",
                alt=(
                    f"Grouped bar chart on {postings} held-out postings. Skills F1 moves from "
                    f"{b_f1:.1f}% for baseline to {a_f1:.1f}% for the final version; field accuracy "
                    f"moves from {b_acc:.1f}% to {a_acc:.1f}%."
                ),
            )
    with error_col:
        with st.container(border=True, height="stretch"):
            st.subheader("Skill errors", anchor=False)
            st.caption(f"Lower is better · total extra or missed skills across {postings} postings")
            st.altair_chart(
                error_chart,
                width="stretch",
                alt=(
                    f"Grouped bar chart of skill errors. Extra skills move from {b_extra} for "
                    f"baseline to {a_extra} for the final version; missed skills move from "
                    f"{b_missed} to {a_missed}."
                ),
            )

    scorecard = pd.DataFrame([
        {
            "Metric": "Skills F1",
            "Baseline": f"{b_f1:.1f}%",
            "Final": f"{a_f1:.1f}%",
            "Change": f"{signed(a_f1 - b_f1, 1)} pts",
            "Better run": better_run(b_f1, a_f1),
        },
        {
            "Metric": "Field accuracy",
            "Baseline": f"{b_acc:.1f}%",
            "Final": f"{a_acc:.1f}%",
            "Change": f"{signed(a_acc - b_acc, 1)} pts",
            "Better run": better_run(b_acc, a_acc),
        },
        {
            "Metric": "Extra skills",
            "Baseline": str(b_extra),
            "Final": str(a_extra),
            "Change": skill_delta(a_extra - b_extra),
            "Better run": better_run(b_extra, a_extra, higher_is_better=False),
        },
        {
            "Metric": "Missed skills",
            "Baseline": str(b_missed),
            "Final": str(a_missed),
            "Change": skill_delta(a_missed - b_missed),
            "Better run": better_run(b_missed, a_missed, higher_is_better=False),
        },
    ])

    with st.container(border=True):
        st.subheader("Scorecard", anchor=False)
        st.caption(
            "Higher is better: Skills F1 and field accuracy. Lower is better: extra and missed skills."
        )
        st.dataframe(
            scorecard,
            hide_index=True,
            width="stretch",
            alt=(
                f"Scorecard comparing baseline and final extraction on {postings} held-out postings. "
                f"Skills F1: {b_f1:.1f}% to {a_f1:.1f}%. Field accuracy: {b_acc:.1f}% to "
                f"{a_acc:.1f}%. Extra skills: {b_extra} to {a_extra}. Missed skills: "
                f"{b_missed} to {a_missed}."
            ),
            column_config={
                "Metric": st.column_config.TextColumn("Metric", width="medium"),
                "Baseline": st.column_config.TextColumn("Baseline", width="small"),
                "Final": st.column_config.TextColumn("Final", width="small"),
                "Change": st.column_config.TextColumn("Change", width="small"),
                "Better run": st.column_config.TextColumn("Better run", width="small"),
            },
        )

        traces = (eval_data or {}).get("traces") or {}
        if traces:
            total = len(traces)
            first_pass = final_pass = 0
            for entry in traces.values():
                attempts = entry.get("after") or []
                if not attempts:
                    continue
                if len(attempts) == 1 and not attempts[0].get("errors"):
                    first_pass += 1
                if not attempts[-1].get("errors"):
                    final_pass += 1
            st.space("small")
            st.markdown(
                f"**Validation:** {first_pass} of {total} records passed on the first attempt "
                f"({100 * first_pass / total:.1f}%); {final_pass} of {total} passed after one "
                f"retry ({100 * final_pass / total:.1f}%)."
            )
            st.caption(
                "Baseline only checks that the reply is valid JSON. The final version also enforces "
                "the JSON schema and business rules, so the two pass rates are not directly comparable."
            )
        st.caption(
            "Rules were tuned on the development set only. This is a small, single-run test set, "
            "so small differences may be noise."
        )
else:
    st.info("Evaluation data is unavailable. Add test_results.json next to app.py.",
            icon=":material/info:")
