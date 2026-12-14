import io
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Apollo Healthcare | Analytics",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------- Theme / styling ----------
st.markdown("""
<style>
    .block-container {padding-top: 1.35rem; padding-bottom: 2rem;}
    [data-testid="stMetric"] {
        background: linear-gradient(135deg, rgba(27, 65, 112, .10), rgba(0, 166, 166, .08));
        border: 1px solid rgba(120, 150, 180, .22);
        padding: 15px 17px;
        border-radius: 13px;
    }
    [data-testid="stMetricLabel"] {font-size: .88rem;}
    [data-testid="stMetricValue"] {font-weight: 700;}
    .section-note {color: #7b8794; font-size: .88rem;}
    div[data-testid="stTabs"] button {font-weight: 600;}
</style>
""", unsafe_allow_html=True)

APPT_FILE = "apollo_appointments_fact.csv"
DOC_FILE = "apollo_doctors_dim.csv"

@st.cache_data(show_spinner="Loading appointment data...")
def load_csv(source):
    return pd.read_csv(source)

def get_default_file(filename, uploaded_file):
    if uploaded_file is not None:
        return uploaded_file
    candidates = [
        Path(filename),
        Path.cwd() / filename,
        Path("/mnt/data") / filename,
        Path("/mnt/data") / filename.replace(".csv", "(1).csv"),
    ]
    for path in candidates:
        if path.exists():
            return path
    return None

def money(value):
    return f"₹{value:,.0f}"

def safe_pct(value):
    return f"{value:.1%}" if pd.notna(value) else "—"

def make_chart(fig, height=360):
    fig.update_layout(
        height=height,
        margin=dict(l=10, r=10, t=55, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(size=12),
        legend_title_text="",
    )
    st.plotly_chart(fig, use_container_width=True)

# ---------- Header ----------
st.title("🏥 Apollo Healthcare Analytics")
st.caption("Appointment operations • No-show behaviour • Revenue • Patient experience • Doctor performance")

with st.sidebar:
    st.header("Data")
    appt_upload = st.file_uploader("Appointments fact CSV", type="csv", key="appt")
    doc_upload = st.file_uploader("Doctors dimension CSV", type="csv", key="docs")
    st.caption("You can upload the two CSVs, or place them beside app.py using the filenames shown in the README.")

appt_source = get_default_file(APPT_FILE, appt_upload)
doc_source = get_default_file(DOC_FILE, doc_upload)

if appt_source is None or doc_source is None:
    st.info(
        "Upload both datasets in the sidebar to open the dashboard. "
        "Expected files: `apollo_appointments_fact.csv` and `apollo_doctors_dim.csv`."
    )
    st.stop()

try:
    appointments = load_csv(appt_source)
    doctors = load_csv(doc_source)
except Exception as exc:
    st.error(f"Could not read the uploaded CSV: {exc}")
    st.stop()

required_appt = {
    "appointment_id", "patient_id", "doctor_id", "appointment_date",
    "appointment_status", "no_show_flag", "revenue_realized", "specialty",
    "city", "booking_channel", "appointment_type", "patient_age",
}
required_doc = {"doctor_id", "doctor_name", "experience_years", "rating"}
missing_a = required_appt - set(appointments.columns)
missing_d = required_doc - set(doctors.columns)
if missing_a or missing_d:
    st.error(f"Missing required columns. Appointments: {sorted(missing_a)} | Doctors: {sorted(missing_d)}")
    st.stop()

appointments["appointment_date"] = pd.to_datetime(appointments["appointment_date"], errors="coerce")
for col in ["revenue_realized", "no_show_flag", "patient_age", "wait_time_minutes",
            "patient_satisfaction_score", "doctor_utilization_pct", "booking_lead_days"]:
    if col in appointments.columns:
        appointments[col] = pd.to_numeric(appointments[col], errors="coerce")

# Keep fact-table attributes as the primary fields and append doctor dimension details.
doctor_fields = [c for c in [
    "doctor_id", "doctor_name", "qualification", "experience_years",
    "rating", "total_reviews", "accepts_insurance", "teleconsult_enabled",
    "avg_slot_duration_min"
] if c in doctors.columns]
data = appointments.merge(doctors[doctor_fields], on="doctor_id", how="left", validate="many_to_one")

# Scheduled rows do not have a final outcome. Exclude them from historical outcome rates.
historical = data[data["appointment_status"].ne("Scheduled")].copy()
completed = data[data["appointment_status"].eq("Completed")].copy()

# ---------- Sidebar filters ----------
with st.sidebar:
    st.divider()
    st.header("Dashboard filters")
    min_date = data["appointment_date"].min()
    max_date = data["appointment_date"].max()
    if pd.isna(min_date) or pd.isna(max_date):
        st.error("The appointment_date column does not contain valid dates.")
        st.stop()
    date_range = st.date_input(
        "Appointment date range",
        value=(min_date.date(), max_date.date()),
        min_value=min_date.date(),
        max_value=max_date.date(),
    )
    if isinstance(date_range, tuple) and len(date_range) == 2:
        start_date, end_date = date_range
    else:
        start_date = end_date = date_range

    def options_for(column):
        return sorted(data[column].dropna().astype(str).unique().tolist()) if column in data else []

    cities = st.multiselect("City", options_for("city"))
    specialties = st.multiselect("Specialty", options_for("specialty"))
    channels = st.multiselect("Booking channel", options_for("booking_channel"))
    appt_types = st.multiselect("Appointment type", options_for("appointment_type"))

filtered = data[
    data["appointment_date"].dt.date.between(start_date, end_date)
].copy()
for col, selected in [
    ("city", cities), ("specialty", specialties),
    ("booking_channel", channels), ("appointment_type", appt_types)
]:
    if selected:
        filtered = filtered[filtered[col].astype(str).isin(selected)]

filtered_hist = filtered[filtered["appointment_status"].ne("Scheduled")].copy()
filtered_completed = filtered[filtered["appointment_status"].eq("Completed")].copy()
filtered_no_show = filtered_hist[filtered_hist["no_show_flag"].eq(1)].copy()

# ---------- KPI row ----------
st.subheader("Executive overview")
st.markdown(
    f"<div class='section-note'>Showing {start_date:%d %b %Y} – {end_date:%d %b %Y} "
    f"• {len(filtered):,} appointment records after filters</div>",
    unsafe_allow_html=True,
)
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Appointments", f"{len(filtered):,}")
k2.metric("Completed", f"{len(filtered_completed):,}")
ns_rate = filtered_hist["no_show_flag"].mean() if len(filtered_hist) else np.nan
k3.metric("No-show rate", safe_pct(ns_rate))
k4.metric("Revenue realised", money(filtered_completed["revenue_realized"].sum()))
k5.metric("Unique patients", f"{filtered['patient_id'].nunique():,}")

tabs = st.tabs(["Overview", "No-show analysis", "Revenue", "Patient & quality", "Doctors", "Data notes"])

# ---------- Overview ----------
with tabs[0]:
    left, right = st.columns([1.55, 1])
    with left:
        st.markdown("#### Appointment volume over time")
        trend = filtered_hist.dropna(subset=["appointment_date"]).copy()
        if not trend.empty:
            trend["month"] = trend["appointment_date"].dt.to_period("M").dt.to_timestamp()
            monthly = trend.groupby("month").size().reset_index(name="Appointments")
            fig = px.line(monthly, x="month", y="Appointments", markers=True)
            fig.update_traces(line_width=3)
            make_chart(fig, 370)
        else:
            st.info("No historical appointments for the selected filters.")
    with right:
        st.markdown("#### Appointment outcomes")
        outcomes = filtered_hist["appointment_status"].value_counts().rename_axis("Status").reset_index(name="Count")
        if not outcomes.empty:
            fig = px.pie(outcomes, names="Status", values="Count", hole=.58)
            fig.update_traces(textposition="inside", textinfo="percent+label")
            make_chart(fig, 370)
        else:
            st.info("No final appointment outcomes in this selection.")

    left, right = st.columns(2)
    with left:
        st.markdown("#### Booking channel mix")
        channel = filtered_hist["booking_channel"].value_counts().rename_axis("Channel").reset_index(name="Appointments")
        if not channel.empty:
            make_chart(px.bar(channel, x="Channel", y="Appointments", text_auto=True), 330)
    with right:
        st.markdown("#### Appointment type")
        types = filtered_hist["appointment_type"].value_counts().rename_axis("Type").reset_index(name="Appointments")
        if not types.empty:
            make_chart(px.bar(types, x="Type", y="Appointments", color="Type"), 330)

# ---------- No-show ----------
with tabs[1]:
    st.markdown("#### No-show behaviour")
    st.caption("No-show rate = no-show appointments ÷ appointments with a final outcome. Scheduled records are excluded.")
    a, b, c = st.columns(3)
    a.metric("No-show appointments", f"{len(filtered_no_show):,}")
    b.metric("Historical appointments", f"{len(filtered_hist):,}")
    b.metric("No-show rate", safe_pct(ns_rate))
    c.metric("Average booking lead", f"{filtered_hist['booking_lead_days'].mean():.1f} days" if len(filtered_hist) else "—")

    left, right = st.columns(2)
    with left:
        st.markdown("#### No-show rate by specialty")
        if len(filtered_hist):
            spec = filtered_hist.groupby("specialty", dropna=False)["no_show_flag"].mean().mul(100).sort_values(ascending=False).head(12).reset_index(name="No-show rate (%)")
            make_chart(px.bar(spec, x="No-show rate (%)", y="specialty", orientation="h", color="No-show rate (%)"), 430)
    with right:
        st.markdown("#### No-show rate by booking channel")
        if len(filtered_hist):
            ch = filtered_hist.groupby("booking_channel")["no_show_flag"].mean().mul(100).sort_values(ascending=False).reset_index(name="No-show rate (%)")
            make_chart(px.bar(ch, x="booking_channel", y="No-show rate (%)", color="No-show rate (%)"), 430)

    left, right = st.columns(2)
    with left:
        st.markdown("#### Booking lead time and no-shows")
        if len(filtered_hist):
            bins = [-1, 0, 3, 7, 14, 30, 999]
            labels = ["Same day", "1–3 days", "4–7 days", "8–14 days", "15–30 days", ">30 days"]
            lead = filtered_hist.copy()
            lead["Lead-time group"] = pd.cut(lead["booking_lead_days"], bins=bins, labels=labels)
            lead_summary = lead.groupby("Lead-time group", observed=False)["no_show_flag"].mean().mul(100).reset_index(name="No-show rate (%)")
            make_chart(px.bar(lead_summary, x="Lead-time group", y="No-show rate (%)"), 350)
    with right:
        st.markdown("#### No-show rate by time of day")
        if len(filtered_hist) and "time_of_day" in filtered_hist:
            tod = filtered_hist.groupby("time_of_day")["no_show_flag"].mean().mul(100).reset_index(name="No-show rate (%)")
            make_chart(px.bar(tod, x="time_of_day", y="No-show rate (%)", category_orders={"time_of_day": ["Morning", "Afternoon", "Evening"]}), 350)

    st.markdown("#### Reminder type and no-show rate")
    if len(filtered_hist) and "reminder_type" in filtered_hist:
        reminder = filtered_hist.groupby("reminder_type")["no_show_flag"].mean().mul(100).sort_values().reset_index(name="No-show rate (%)")
        make_chart(px.bar(reminder, x="reminder_type", y="No-show rate (%)"), 350)

# ---------- Revenue ----------
with tabs[2]:
    st.markdown("#### Revenue performance")
    rev_total = filtered_completed["revenue_realized"].sum()
    avg_fee = filtered_completed["actual_fee_charged"].mean() if len(filtered_completed) and "actual_fee_charged" in filtered_completed else np.nan
    r1, r2, r3 = st.columns(3)
    r1.metric("Revenue realised", money(rev_total))
    r2.metric("Completed consultations", f"{len(filtered_completed):,}")
    r3.metric("Average fee charged", money(avg_fee) if pd.notna(avg_fee) else "—")

    left, right = st.columns(2)
    with left:
        st.markdown("#### Revenue by city")
        city_rev = filtered_completed.groupby("city")["revenue_realized"].sum().sort_values(ascending=False).head(12).reset_index()
        if not city_rev.empty:
            city_rev["revenue_realized"] = city_rev["revenue_realized"].round(0)
            make_chart(px.bar(city_rev, x="revenue_realized", y="city", orientation="h", labels={"revenue_realized": "Revenue (₹)"}), 420)
    with right:
        st.markdown("#### Revenue by payment mode")
        if "payment_mode" in filtered_completed:
            pay = filtered_completed.groupby("payment_mode")["revenue_realized"].sum().reset_index()
            if not pay.empty:
                make_chart(px.pie(pay, names="payment_mode", values="revenue_realized", hole=.45), 420)

    st.markdown("#### Insurance coverage and patient out-of-pocket amount")
    if "insurance_coverage" in filtered_completed and "patient_out_of_pocket" in filtered_completed:
        insurance = filtered_completed.groupby("insurance_coverage")["patient_out_of_pocket"].mean().reset_index()
        if not insurance.empty:
            make_chart(px.bar(insurance, x="insurance_coverage", y="patient_out_of_pocket", text_auto=",.0f",
                              labels={"patient_out_of_pocket": "Average out-of-pocket (₹)"}), 330)

    st.info("Revenue realised is summed only for Completed appointments. The source data records zero actual_fee_charged and revenue_realized for non-completed appointments; therefore, this dashboard does not label those zero values as lost revenue.")

# ---------- Patient & quality ----------
with tabs[3]:
    st.markdown("#### Patient profile")
    left, right = st.columns(2)
    with left:
        age = filtered["age_group"].value_counts().rename_axis("Age group").reset_index(name="Patients") if "age_group" in filtered else pd.DataFrame()
        if not age.empty:
            make_chart(px.bar(age, x="Age group", y="Patients"), 350)
    with right:
        gender = filtered["patient_gender"].value_counts().rename_axis("Gender").reset_index(name="Appointments") if "patient_gender" in filtered else pd.DataFrame()
        if not gender.empty:
            make_chart(px.pie(gender, names="Gender", values="Appointments", hole=.45), 350)

    st.markdown("#### Patient experience (Completed appointments)")
    q1, q2, q3 = st.columns(3)
    avg_wait = filtered_completed["wait_time_minutes"].mean() if "wait_time_minutes" in filtered_completed else np.nan
    avg_sat = filtered_completed["patient_satisfaction_score"].mean() if "patient_satisfaction_score" in filtered_completed else np.nan
    avg_duration = filtered_completed["consultation_duration_min"].mean() if "consultation_duration_min" in filtered_completed else np.nan
    q1.metric("Average wait", f"{avg_wait:.1f} min" if pd.notna(avg_wait) else "—")
    q2.metric("Average satisfaction", f"{avg_sat:.2f} / 5" if pd.notna(avg_sat) else "—")
    q3.metric("Average consultation", f"{avg_duration:.1f} min" if pd.notna(avg_duration) else "—")

    quality = filtered_completed.dropna(subset=["wait_time_minutes", "patient_satisfaction_score"])
    if not quality.empty:
        fig = px.scatter(quality, x="wait_time_minutes", y="patient_satisfaction_score",
                         color="specialty", opacity=.55,
                         labels={"wait_time_minutes": "Wait time (minutes)", "patient_satisfaction_score": "Satisfaction (1–5)"},
                         hover_data=["city", "appointment_date"])
        make_chart(fig, 420)

# ---------- Doctors ----------
with tabs[4]:
    st.markdown("#### Doctor performance")
    doctor_summary = filtered_completed.groupby(["doctor_id", "doctor_name", "specialty"], dropna=False).agg(
        Completed_appointments=("appointment_id", "count"),
        Revenue=("revenue_realized", "sum"),
        Avg_wait_minutes=("wait_time_minutes", "mean"),
        Avg_satisfaction=("patient_satisfaction_score", "mean"),
        Avg_utilization_pct=("doctor_utilization_pct", "mean"),
    ).reset_index()
    if not doctor_summary.empty:
        d1, d2 = st.columns(2)
        d1.metric("Doctors with completed appointments", f"{doctor_summary['doctor_id'].nunique():,}")
        d2.metric("Average doctor satisfaction", f"{doctor_summary['Avg_satisfaction'].mean():.2f} / 5")
        left, right = st.columns(2)
        with left:
            top_rev = doctor_summary.nlargest(10, "Revenue")
            make_chart(px.bar(top_rev, x="Revenue", y="doctor_name", orientation="h",
                              labels={"doctor_name": "Doctor", "Revenue": "Revenue (₹)"}), 420)
        with right:
            if "rating" in data:
                ratings = doctors.nlargest(10, "rating")[["doctor_name", "rating", "specialty"]]
                make_chart(px.bar(ratings, x="rating", y="doctor_name", color="specialty", orientation="h",
                                  labels={"rating": "Platform rating", "doctor_name": "Doctor"}), 420)
        st.markdown("#### Doctor-level detail")
        display = doctor_summary.sort_values("Revenue", ascending=False).copy()
        display["Revenue"] = display["Revenue"].map(money)
        display["Avg_wait_minutes"] = display["Avg_wait_minutes"].round(1)
        display["Avg_satisfaction"] = display["Avg_satisfaction"].round(2)
        display["Avg_utilization_pct"] = display["Avg_utilization_pct"].round(1)
        st.dataframe(display, use_container_width=True, hide_index=True)
    else:
        st.info("No completed appointments for the selected filters.")

# ---------- Data notes ----------
with tabs[5]:
    st.markdown("#### Data definitions and interpretation")
    st.markdown("""
    - **Appointments:** all rows in the filtered appointment fact table, including Scheduled records.
    - **No-show rate:** `no_show_flag` mean among records whose status is not `Scheduled`. Scheduled appointments are excluded because their final outcome is not yet known.
    - **Completed:** appointments where `appointment_status == Completed`.
    - **Revenue realised:** sum of `revenue_realized` for Completed appointments only.
    - **Patient experience:** wait time, consultation duration, and satisfaction are evaluated on Completed appointments because those fields are null for non-completed rows.
    - **Doctor details:** doctor attributes are joined using `doctor_id` from the doctors dimension table.
    """)
    st.markdown("#### Dataset checks")
    c1, c2, c3 = st.columns(3)
    c1.metric("Appointment rows", f"{len(appointments):,}")
    c2.metric("Doctor records", f"{len(doctors):,}")
    c3.metric("Unmatched doctor IDs", f"{appointments.loc[~appointments['doctor_id'].isin(doctors['doctor_id']), 'doctor_id'].nunique():,}")
    st.caption(f"Appointment date coverage: {appointments['appointment_date'].min().date()} to {appointments['appointment_date'].max().date()}")
    st.caption("Missing values are retained as missing; they are not silently converted to zero.")

# ---------- Export ----------
st.divider()
csv_bytes = filtered.to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇️ Download filtered appointment data (CSV)",
    data=csv_bytes,
    file_name="apollo_filtered_appointments.csv",
    mime="text/csv",
)
st.caption("Apollo Healthcare Analytics • Built with Streamlit, Pandas and Plotly")
