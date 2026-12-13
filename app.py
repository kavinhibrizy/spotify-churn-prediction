import joblib
import pandas as pd
import streamlit as st

ARTIFACT_PATH = "models/churn_pipeline.joblib"
artifact = joblib.load(ARTIFACT_PATH)
model = artifact["model"]
threshold = artifact["threshold"]

st.set_page_config(page_title="Spotify Churn", page_icon="🎧", layout="centered")
st.title("🎧 Spotify Churn Risk")
st.caption(f"Decision threshold: {threshold:.2f} (tuned on training data only)")

with st.form("user_form"):
    col1, col2 = st.columns(2)
    with col1:
        gender = st.selectbox("Gender", ["Female", "Male", "Other"])
        age = st.slider("Age", 16, 59, 35)
        country = st.selectbox("Country", ["AU", "CA", "DE", "FR", "IN", "PK", "UK", "US"])
        subscription = st.selectbox("Subscription", ["Free", "Premium", "Student", "Family"])
        device = st.selectbox("Device", ["Desktop", "Mobile", "Web"])
    with col2:
        listening = st.slider("Listening time (min/week)", 0, 300, 150)
        songs = st.slider("Songs played per day", 1, 100, 50)
        skip = st.slider("Skip rate", 0.0, 0.6, 0.30, 0.01)
        ads = st.slider("Ads listened per week", 0, 50, 0)
        offline = st.checkbox("Offline listening", value=False)
    submitted = st.form_submit_button("Predict churn risk")

if submitted:
    row = pd.DataFrame(
        [{
            "gender": gender,
            "age": age,
            "country": country,
            "subscription_type": subscription,
            "listening_time": listening,
            "songs_played_per_day": songs,
            "skip_rate": skip,
            "device_type": device,
            "ads_listened_per_week": ads,
            "offline_listening": int(offline),
        }]
    )[artifact["features"]]

    proba = float(model.predict_proba(row)[0, 1])
    st.metric("Churn probability", f"{proba:.1%}")
    st.progress(min(proba, 1.0))
    if proba >= threshold:
        st.error("High risk — offer a retention incentive.")
    else:
        st.success("Low risk — keep standard engagement.")
