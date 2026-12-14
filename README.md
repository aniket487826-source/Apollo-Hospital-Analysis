# 🏥 Apollo Healthcare Analytics

An interactive dashboard for appointment operations, no-show behaviour, revenue, patient experience and doctor performance, built with Streamlit, Pandas and Plotly.

**🔗 Live dashboard:** [apollo-hospital.streamlit.app](https://apollo-hospital.streamlit.app)

## Highlights (2022–2024)

| Metric | Value |
|---|---|
| Appointment records | 75,000 |
| Unique patients | 32,705 |
| Doctors in dimension table | 320 |
| Completed appointments | 55,275 |
| No-show rate* | 15.9% |
| Revenue realised | ₹7,38,93,798 |
| Average wait time | 11.5 min |
| Average satisfaction | 4.07 / 5 |

\*Share of appointments with a final outcome (Scheduled records excluded).

## Key findings

- **Reminders:** appointments with no reminder had a 30.2% no-show rate, against 11.4% with SMS + WhatsApp + Call.
- **Lead time:** no-shows were 14.3% for bookings 1–3 days ahead and 20.0% for 15–30 days ahead.
- **Specialty:** Psychiatry (24.5%) and Dermatology (21.3%) were highest; Neurology (10.7%) was lowest.
- **Time of day:** Morning slots (13.7%) had fewer no-shows than Afternoon (17.8%) or Evening (18.4%).

These are observed associations, not proof of cause.

## Features

- Filters for date range, city, specialty, booking channel and appointment type
- Tabs: Overview, No-show analysis, Revenue, Patient & quality, Doctors, Data notes
- CSV upload from the sidebar and export of filtered data

## Project structure

```
├── app.py                          # Streamlit dashboard
├── app.ipynb                       # Exploratory analysis
├── requirements.txt
├── apollo_appointments_fact.csv    # 75,000 rows × 52 columns
├── apollo_doctors_dim.csv          # 320 rows × 15 columns
└── Data_Dictionary.docx            # Column definitions
```

## Data model

`apollo_appointments_fact.doctor_id` → `apollo_doctors_dim.doctor_id` (many-to-one). See `Data_Dictionary.docx` for every column.

## Metric definitions

- **No-show rate:** mean of `no_show_flag` where status is not `Scheduled`
- **Revenue realised:** sum of `revenue_realized` for `Completed` appointments
- **Wait time and satisfaction:** `Completed` appointments only
# Apollo-Hospital-Analysis
# Apollo-Hospital-Analysis
