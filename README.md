# Prompt-to-Dashboard App (Streamlit)

This app lets you enter a natural-language prompt and generate a dashboard from a CSV file using Plotly. You can download the results as a single HTML page or a ZIP of PNG images. It’s a Power BI–style MVP that you can later connect to the Power BI REST API for report export if desired.

## Quick Start

1. Create a Python virtual environment (recommended) and activate it.
2. Install dependencies: `pip install -r requirements.txt`
3. Run the app: `streamlit run app.py`

## Usage

- Upload a CSV or use the built-in sample dataset.
- Describe what you want (e.g., "Show sales by region over time with top 10 products").
- The app will infer charts and render a mini dashboard.
- Use the download buttons to export HTML or PNGs as a ZIP.

## Notes

- This MVP does not generate a `.pbix` file. Direct `.pbix` creation is not publicly supported by Power BI APIs. You can extend this app to push datasets and reports to Power BI Service and then export to PDF/PowerPoint via the Power BI REST API.