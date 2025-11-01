import io
import json
import zipfile
from datetime import datetime
from typing import List, Dict, Any, Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.io as pio
import streamlit as st

st.set_page_config(page_title="Prompt to Dashboard", layout="wide")


def infer_column_types(df: pd.DataFrame) -> Dict[str, List[str]]:
    numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    datetime_cols = [c for c in df.columns if pd.api.types.is_datetime64_any_dtype(df[c])]
    categorical_cols = [c for c in df.columns if c not in numeric_cols + datetime_cols]
    # Try to coerce obvious date-like strings
    for c in categorical_cols:
        if any(k in c.lower() for k in ["date", "time", "year", "month", "quarter"]):
            try:
                df[c] = pd.to_datetime(df[c])
                datetime_cols.append(c)
            except Exception:
                pass
    categorical_cols = [c for c in df.columns if c not in numeric_cols + datetime_cols]
    return {
        "numeric": numeric_cols,
        "datetime": datetime_cols,
        "categorical": categorical_cols,
    }


def tokenize(text: str) -> List[str]:
    return [t.strip().lower() for t in text.replace("/", " ").replace("-", " ").split() if t.strip()]


def match_columns_from_prompt(prompt: str, df: pd.DataFrame) -> Dict[str, Optional[str]]:
    tokens = tokenize(prompt)
    cols = df.columns.tolist()
    best_time = None
    best_cat = None
    best_num = None
    # simple fuzzy match by containment
    for c in cols:
        cl = c.lower()
        if any(t in cl for t in ["date", "time", "year", "month", "quarter"]):
            best_time = best_time or c
        if any(t in cl for t in ["region", "category", "segment", "state", "country", "product", "dept", "team", "city"]):
            best_cat = best_cat or c
        if any(t in cl for t in ["sales", "revenue", "amount", "profit", "score", "value", "qty", "quantity"]):
            best_num = best_num or c
    # fallback: choose by type
    types = infer_column_types(df)
    if best_time is None and types["datetime"]:
        best_time = types["datetime"][0]
    if best_cat is None and types["categorical"]:
        best_cat = types["categorical"][0]
    if best_num is None and types["numeric"]:
        best_num = types["numeric"][0]
    return {"time": best_time, "category": best_cat, "value": best_num}


def parse_prompt_to_charts(prompt: str, df: pd.DataFrame) -> List[Dict[str, Any]]:
    prompt_l = prompt.lower()
    types = infer_column_types(df)
    cols = match_columns_from_prompt(prompt, df)

    wants_trend = any(k in prompt_l for k in ["trend", "over time", "time series", "monthly", "weekly", "quarterly", "yearly"])
    wants_top = any(k in prompt_l for k in ["top", "best", "highest", "most"])
    wants_distribution = any(k in prompt_l for k in ["distribution", "histogram", "density", "spread"])
    wants_breakdown = any(k in prompt_l for k in ["by ", "split", "group", "per "])  # crude

    charts: List[Dict[str, Any]] = []

    # Time trend line
    if wants_trend and cols["time"] and cols["value"]:
        charts.append({
            "type": "line",
            "x": cols["time"],
            "y": cols["value"],
            "color": cols["category"] if wants_breakdown and cols["category"] else None,
            "title": f"{cols['value']} over {cols['time']}" + (f" by {cols['category']}" if wants_breakdown and cols['category'] else ""),
        })

    # Top categories bar
    if wants_top and cols["category"] and cols["value"]:
        charts.append({
            "type": "bar_top",
            "x": cols["category"],
            "y": cols["value"],
            "top_n": 10,
            "title": f"Top {cols['category']} by {cols['value']}",
        })

    # Distribution of numeric
    if wants_distribution and cols["value"]:
        charts.append({
            "type": "hist",
            "x": cols["value"],
            "title": f"Distribution of {cols['value']}",
        })

    # Fallback set if prompt is vague
    if not charts:
        # If time exists, add a line
        if cols["time"] and cols["value"]:
            charts.append({
                "type": "line",
                "x": cols["time"],
                "y": cols["value"],
                "color": cols["category"],
                "title": f"{cols['value']} over {cols['time']} by {cols['category']}",
            })
        # Always add a category bar if possible
        if cols["category"] and cols["value"]:
            charts.append({
                "type": "bar",
                "x": cols["category"],
                "y": cols["value"],
                "title": f"{cols['value']} by {cols['category']}",
            })
        # Add a numeric distribution
        if cols["value"]:
            charts.append({
                "type": "hist",
                "x": cols["value"],
                "title": f"Distribution of {cols['value']}",
            })

    return charts


def build_figure(chart: Dict[str, Any], df: pd.DataFrame):
    ctype = chart["type"]
    if ctype == "line":
        fig = px.line(df.sort_values(chart["x"]), x=chart["x"], y=chart["y"], color=chart.get("color"))
    elif ctype == "bar_top":
        top_n = chart.get("top_n", 10)
        agg_df = df.groupby(chart["x"], as_index=False)[chart["y"]].sum().sort_values(chart["y"], ascending=False).head(top_n)
        fig = px.bar(agg_df, x=chart["x"], y=chart["y"], text=chart["y"]) 
        fig.update_traces(texttemplate='%{text:.2s}', textposition='outside')
    elif ctype == "bar":
        agg_df = df.groupby(chart["x"], as_index=False)[chart["y"]].sum().sort_values(chart["y"], ascending=False)
        fig = px.bar(agg_df, x=chart["x"], y=chart["y"], text=chart["y"]) 
        fig.update_traces(texttemplate='%{text:.2s}', textposition='outside')
    elif ctype == "hist":
        fig = px.histogram(df, x=chart["x"], nbins=30)
    else:
        fig = px.scatter(df, x=chart.get("x"), y=chart.get("y"))
    fig.update_layout(title=chart.get("title") or "")
    return fig


def render_dashboard(charts: List[Dict[str, Any]], df: pd.DataFrame):
    cols = st.columns(2)
    # Alternate placing charts in two columns
    fig_divs = []
    for idx, c in enumerate(charts):
        fig = build_figure(c, df)
        with cols[idx % 2]:
            st.plotly_chart(fig, use_container_width=True)
        fig_divs.append(pio.to_html(fig, include_plotlyjs='cdn', full_html=False))
    return fig_divs


def build_html_page(fig_divs: List[str], title: str = "Dashboard") -> str:
    body = "\n".join(f"<div style='margin-bottom:24px'>{div}</div>" for div in fig_divs)
    html = f"""
<!doctype html>
<html>
  <head>
    <meta charset='utf-8'/>
    <meta name='viewport' content='width=device-width, initial-scale=1'/>
    <title>{title}</title>
    <style>
      body {{ font-family: Inter, Arial, sans-serif; margin: 24px; }}
      h1 {{ margin-bottom: 12px; }}
      .subtitle {{ color: #666; margin-bottom: 24px; }}
    </style>
  </head>
  <body>
    <h1>{title}</h1>
    <div class='subtitle'>Generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}</div>
    {body}
  </body>
</html>
"""
    return html


def export_png_zip(charts: List[Dict[str, Any]], df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for i, c in enumerate(charts, start=1):
            fig = build_figure(c, df)
            png = fig.to_image(format="png", scale=2)
            name = c.get("title") or f"chart_{i}"
            safe_name = "".join(ch for ch in name if ch.isalnum() or ch in ("_", "-", " ")).strip().replace(" ", "_")
            zf.writestr(f"{safe_name}.png", png)
    buf.seek(0)
    return buf.read()


def load_sample_dataset() -> pd.DataFrame:
    try:
        df = px.data.tips()  # small categorical + numeric
        df.rename(columns={"total_bill": "sales", "time": "period"}, inplace=True)
        return df
    except Exception:
        # Fallback small random dataset
        rng = np.random.default_rng(0)
        df = pd.DataFrame({
            "date": pd.date_range("2023-01-01", periods=120, freq="D"),
            "region": rng.choice(["East", "West", "North", "South"], 120),
            "sales": rng.integers(50, 500, 120),
            "profit": rng.integers(5, 100, 120),
        })
        return df


def main():
    st.title("Prompt to Dashboard (Power BI–style MVP)")
    st.caption("Enter a prompt and a dataset; get charts and downloads.")

    with st.sidebar:
        st.header("Data")
        uploaded = st.file_uploader("Upload CSV", type=["csv"])
        use_sample = st.checkbox("Use sample dataset", value=True)

    if uploaded is not None:
        try:
            df = pd.read_csv(uploaded)
        except Exception:
            st.error("Could not read CSV. Please check the file format.")
            return
    elif use_sample:
        df = load_sample_dataset()
    else:
        st.info("Upload a CSV or enable the sample dataset from the sidebar.")
        return

    st.subheader("Prompt")
    prompt = st.text_input("Describe your dashboard", value="Show sales trend over time and top regions")
    go = st.button("Generate Dashboard")

    if go:
        charts = parse_prompt_to_charts(prompt, df)
        if not charts:
            st.warning("Could not infer charts from prompt. Try being more specific.")
            return
        fig_divs = render_dashboard(charts, df)

        # Downloads
        st.divider()
        st.subheader("Download")
        html_str = build_html_page(fig_divs, title="Generated Dashboard")
        st.download_button("Download as HTML", data=html_str, file_name="dashboard.html", mime="text/html")
        try:
            zip_bytes = export_png_zip(charts, df)
            st.download_button("Download PNGs (ZIP)", data=zip_bytes, file_name="dashboard_pngs.zip", mime="application/zip")
        except Exception as e:
            st.info("PNG export needs 'kaleido'. If it fails, install it and retry.")

    with st.expander("Data preview"):
        st.dataframe(df.head(50), use_container_width=True)


if __name__ == "__main__":
    main()