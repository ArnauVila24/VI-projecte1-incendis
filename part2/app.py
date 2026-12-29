"""
Forest fires in Catalonia (1998-2024) - final visualization.

Run:  streamlit run app.py

Each chart is read from charts/<name>.json, which projecte2_VI.ipynb saves. A chart that has
not been saved yet is shown as a grey placeholder, so adding its file is enough to show it.
"""
import json
from pathlib import Path

import streamlit as st

CHARTS_DIR = Path(__file__).parent / "charts"


def show_chart(name, title, height):
    """Shows a saved Vega-Lite chart with its interactions, or a placeholder of that height."""
    st.markdown(f"**{title}**")
    path = CHARTS_DIR / f"{name}.json"
    if path.exists():
        spec = json.loads(path.read_text(encoding="utf-8"))
        st.vega_lite_chart(spec, width="content", theme=None, key=name)
    else:
        st.html(f"""<div style="height:{height}px; display:flex; align-items:center;
                    justify-content:center; background:#F4F4F2; border:1px dashed #BDBDBD;
                    border-radius:6px; color:#777;">{name.upper()} - pending</div>""")


st.set_page_config(page_title="Forest fires in Catalonia", layout="wide")
st.html("""<style>
    .block-container {padding: 1.2rem 1.5rem 0;}                
    [data-testid="stHeader"] {background: transparent;}         
    /* Q3-Q4: the menu to compare comarques goes above the map, not below the chart */
    :has(> .vega-bindings select[name="comarca2"]) {position: relative;}
    .vega-bindings:has(select[name="comarca2"]) {position: absolute; top: 0; left: 0; margin: 0;}
    /* Q2: its menus go above the chart */
    :has(> .vega-bindings select[name="year_a"]) {display: flex; flex-direction: column;}
    .vega-bindings:has(select[name="year_a"]) {order: -1; display: grid; grid-template-columns: auto auto;
        justify-content: start; gap: 0 16px; margin: 0 0 10px;}
</style>""")

st.markdown("### Forest fires in Catalonia, 1998-2024")

# Top: when the fires happen (periods and weather)
left, right = st.columns(2)
with left:
    show_chart("q1", "Q1. Fires and burned area in three periods", height=260)
with right:
    show_chart("q5", "Q5. Fires, temperature and precipitation", height=260)

# Below: why and where. Q3 and Q4 are one connected chart, and Q2 uses the full height next to it
left, right = st.columns([1062, 540])
with left:
    show_chart("q3_q4", "Q3 and Q4. Causes of fires in each comarca, and where they start", height=930)
with right:
    show_chart("q2", "Q2. Causes throughout the year", height=960)
