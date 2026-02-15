import streamlit as st
import cv2
import numpy as np
import joblib
import time
import os
import requests
from ultralytics import YOLO
from tempfile import NamedTemporaryFile
from streamlit_lottie import st_lottie

# ---------------- PAGE CONFIG ----------------
st.set_page_config(page_title="Nexus AI Traffic Control", layout="wide", page_icon="🚦")

# ---------------- ASSETS & LOTTIE ----------------
def load_lottieurl(url: str):
    try:
        r = requests.get(url, timeout=5)
        if r.status_code != 200:
            return None
        return r.json()
    except Exception:
        return None

# Reliable Lottie animation link
lottie_url = "https://lottie.host/802613b5-3642-498c-859a-18e38596634c/pYVj8V87fL.json"
lottie_traffic = load_lottieurl(lottie_url)

# ---------------- CUSTOM CSS ----------------
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;700&display=swap');
    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    
    .stApp { background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: white; }
    
    .metric-card {
        background: rgba(255, 255, 255, 0.05);
        border-radius: 15px;
        padding: 20px;
        border: 1px solid rgba(255, 255, 255, 0.1);
        text-align: center;
    }
    
    .signal-box {
        border-radius: 20px;
        padding: 40px;
        text-align: center;
        box-shadow: 0 10px 30px rgba(0,0,0,0.5);
        margin: 10px;
    }
    .green-active { background: linear-gradient(145deg, #059669, #10b981); border: 3px solid #34d399; }
    .red-inactive { background: linear-gradient(145deg, #991b1b, #ef4444); opacity: 0.4; filter: grayscale(0.8); }
</style>
""", unsafe_allow_html=True)

# ---------------- LOAD MODELS ----------------
@st.cache_resource
def load_models():
    yolo_model = YOLO("yolov8n.pt")
    model_path = os.path.join("models", "signal_model.pkl")
    try:
        signal_model = joblib.load(model_path)
    except:
        signal_model = None 
    return yolo_model, signal_model

yolo_model, signal_model = load_models()

# ---------------- VEHICLE COUNT (FIXED FOR WINDOWS) ----------------
def count_vehicles(video_file):
    # Use delete=False to avoid PermissionError on Windows
    temp_file = NamedTemporaryFile(delete=False, suffix=".mp4")
    temp_file.write(video_file.read())
    temp_file_path = temp_file.name
    temp_file.close() # Release handle so OpenCV can open it

    cap = cv2.VideoCapture(temp_file_path)
    vehicle_count = 0
    frame_skip = 15 # Increased skip for faster processing
    frame_id = 0

    try:
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: break
            frame_id += 1
            if frame_id % frame_skip == 0:
                results = yolo_model(frame, verbose=False)[0]
                for box in results.boxes:
                    label = yolo_model.names[int(box.cls[0])]
                    if label in ["car", "bus", "truck", "motorcycle"]:
                        vehicle_count += 1
    finally:
        cap.release()
        # Small delay to ensure Windows releases the file lock
        time.sleep(0.2)
        if os.path.exists(temp_file_path):
            try:
                os.remove(temp_file_path)
            except:
                pass 
                
    return vehicle_count

# ---------------- SIDEBAR ----------------
with st.sidebar:
    if lottie_traffic:
        st_lottie(lottie_traffic, height=150, key="traffic_anim")
    else:
        st.title("🚦 Nexus AI")
    st.info("AI-Driven Adaptive Traffic Control System")

# ---------------- MAIN UI ----------------
st.title("🚦 Nexus AI Adaptive Traffic System")

cols = st.columns(4)
lane_uploads = []
for i, col in enumerate(cols):
    with col:
        st.markdown(f"**Lane {i+1}**")
        up = st.file_uploader(f"Video {i+1}", key=f"l{i}", label_visibility="collapsed")
        lane_uploads.append(up)

if st.button("🚀 INITIATE SMART CYCLE", use_container_width=True):
    if all(lane_uploads):
        # 1. Processing
        counts = []
        with st.status("🔍 Analyzing Traffic Density...", expanded=True) as status:
            for i, video in enumerate(lane_uploads):
                st.write(f"Processing Lane {i+1}...")
                counts.append(count_vehicles(video))
            status.update(label="Analysis Complete!", state="complete")

        # 2. Results Dashboard
        m_cols = st.columns(4)
        for i, count in enumerate(counts):
            m_cols[i].markdown(f"""<div class='metric-card'><h4>LANE {i+1}</h4><h1 style='color:#38bdf8'>{count}</h1></div>""", unsafe_allow_html=True)

        # 3. Predict Timing
        if signal_model:
            pred = signal_model.predict([counts])[0]
        else:
            # Smart Fallback logic
            total = sum(counts) if sum(counts) > 0 else 1
            pred = [max(10, (c/total)*100) for c in counts]

        # 4. Interactive Simulation
        st.markdown("### 🎥 Live Signal Execution")
        sim_placeholder = st.empty()
        
        lane_order = sorted([{"id": i, "time": int(t)} for i, t in enumerate(pred)], key=lambda x: x['time'], reverse=True)

        for active in lane_order:
            duration = active['time']
            for sec in range(duration, -1, -1):
                with sim_placeholder.container():
                    r1 = st.columns(2)
                    r2 = st.columns(2)
                    all_lanes = r1 + r2
                    
                    for i in range(4):
                        is_active = (active['id'] == i)
                        status_css = "green-active" if is_active else "red-inactive"
                        all_lanes[i].markdown(f"""
                            <div class="signal-box {status_css}">
                                <h3>LANE {i+1}</h3>
                                <h1 style="font-size: 40px;">{"GO" if is_active else "WAIT"}</h1>
                                <h2>{sec if is_active else "--"}s</h2>
                            </div>
                        """, unsafe_allow_html=True)
                time.sleep(1)
        st.success("Full Traffic Cycle Completed.")
    else:
        st.warning("Please upload all 4 videos.")