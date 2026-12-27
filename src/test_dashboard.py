"""Dashboard numbers must equal the SQL answers. Run: python src/test_dashboard.py"""
import os, sys, pandas as pd
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")); sys.path.insert(0, "app"); from ask import parse
from streamlit.testing.v1 import AppTest
at = AppTest.from_file("../app/streamlit_app.py", default_timeout=90).run(); assert not at.exception, at.exception
def kpis(): return {m.label: m.value for m in at.metric}
print(kpis()); assert kpis()["Orders"] == "173,726"
at.multiselect[1].set_value(["00-04 night"]).run(); k = kpis(); print(k)
q6 = pd.read_csv("outputs/Q6.csv").set_index("band"); q4 = pd.read_csv("outputs/Q4.csv").set_index("band"); q8 = pd.read_csv("outputs/Q8.csv"); q12 = pd.read_csv("outputs/Q12.csv")
assert float(k["Margin per order (Rs)"]) == q6.cm_per_order["night"] and float(k["AOV (Rs)"]) == q4.aov["night"]
assert k["Repeat rate %"] == f"{q8.night_repeat_pct[0]:.1f}" and k["Lift in night orders per user"] == f"{q12.lift_pct[0]:.2f}%"
at.multiselect[0].set_value(["Hyderabad"]).run(); assert kpis()["Margin per order (Rs)"] == "-52.14"; assert not at.exception
at.selectbox(key="dc").set_value("Hyderabad").run(); assert not at.exception
at.selectbox[2].set_value("SHYD00").run(); assert not at.exception
for t, want in {"Which city has the worst night margin?": ("Margin per order (Rs)", "city"), "night orders by week in Mumbai": ("Orders", "week_no"),
                "on-time night vs day": ("On-time %", "band"), "repeat rate at night": ("Repeat rate %", None)}.items():
    assert parse(t)[:2] == want, (t, parse(t)); at.text_input[0].set_value(t).run(); assert not at.exception, t
at.multiselect[0].set_value([]).run(); at.select_slider[0].set_value((1, 4)).run(); assert not at.exception   # empty selection: no night before launch
print("dashboard matches SQL answers")
