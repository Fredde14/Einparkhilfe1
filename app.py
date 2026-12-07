import os
import sys
import time
import streamlit as st
from PIL import Image

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from models.parking_model import load_parking_model

# --- SEITEN-KONFIGURATION ---
st.set_page_config(
    page_title="KI Parkassistent | Smart Parking Guide",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# --- HOCHWERTIGES CUSTOM CSS (EDLES BLAU & VERLÄUFE) ---
st.markdown("""
<style>
    .main {
        background: linear-gradient(135deg, #f4f7f6 0%, #e9ecef 100%);
        font-family: 'Inter', sans-serif;
    }
    .app-header {
        background: linear-gradient(135deg, #0f2027 0%, #203a43 50%, #2c5364 100%);
        padding: 28px 32px;
        border-radius: 16px;
        color: white;
        box-shadow: 0 10px 25px rgba(15, 32, 39, 0.2);
        margin-bottom: 30px;
        display: flex;
        align-items: center;
        justify-content: space-between;
    }
    .app-header h1 {
        color: #ffffff !important;
        font-weight: 800;
        margin: 0;
        font-size: 2.2rem;
        letter-spacing: -0.5px;
    }
    .app-header p {
        color: #a0aec0 !important;
        margin: 5px 0 0 0;
        font-size: 1.05rem;
    }
    .app-logo-badge {
        background: rgba(255, 255, 255, 0.1);
        border: 1px solid rgba(255, 255, 255, 0.2);
        padding: 10px 18px;
        border-radius: 12px;
        font-size: 1.2rem;
        font-weight: bold;
        color: #63b3ed;
        display: flex;
        align-items: center;
        gap: 8px;
        backdrop-filter: blur(5px);
    }
    .custom-card {
        background-color: #ffffff;
        border-radius: 16px;
        padding: 28px;
        box-shadow: 0 6px 20px rgba(0,0,0,0.06);
        border: 1px solid #e2e8f0;
        margin-bottom: 24px;
    }
    .workflow-stepper {
        display: flex;
        justify-content: space-between;
        background-color: #ffffff;
        padding: 16px 24px;
        border-radius: 12px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.04);
        margin-bottom: 28px;
        border: 1px solid #e2e8f0;
        font-weight: 600;
        font-size: 0.95rem;
    }
    .step-active { color: #3182ce; border-bottom: 2px solid #3182ce; padding-bottom: 2px; }
    .step-inactive { color: #a0aec0; }
    
    .metric-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 12px;
        margin-top: 12px;
        margin-bottom: 16px;
    }
    .metric-box {
        background: linear-gradient(135deg, #1a365d 0%, #2b6cb0 100%);
        color: white;
        padding: 16px 12px;
        border-radius: 12px;
        text-align: center;
        box-shadow: 0 4px 10px rgba(26, 54, 93, 0.15);
    }
    .metric-label {
        font-size: 0.78rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #bee3f8;
        margin-bottom: 4px;
    }
    .metric-value {
        font-size: 1.45rem;
        font-weight: 800;
        color: #ffffff;
    }

    .step-tile {
        background: #f8fafc;
        border: 1px solid #cbd5e1;
        border-left: 5px solid #94a3b8;
        border-radius: 12px;
        padding: 16px 18px;
        margin-bottom: 12px;
        transition: all 0.2s ease;
    }
    .step-tile-active {
        background: linear-gradient(135deg, #ebf8ff 0%, #bee3f8 100%);
        border: 1px solid #3182ce;
        border-left: 6px solid #2b6cb0;
        box-shadow: 0 4px 14px rgba(49, 130, 206, 0.18);
    }
    .step-tile-title {
        font-weight: 800;
        font-size: 1.05rem;
        color: #1a365d;
        margin-bottom: 4px;
    }
    .step-tile-desc {
        font-size: 0.95rem;
        color: #2d3748;
        line-height: 1.45;
    }

    .parking-sim-box {
        background: linear-gradient(135deg, #ebf8ff 0%, #e2e8f0 100%);
        border: 2px dashed #3182ce;
        border-radius: 14px;
        padding: 20px;
        text-align: center;
        margin-top: 10px;
    }
    div.stButton > button {
        background: linear-gradient(135deg, #2b6cb0 0%, #2c5282 100%);
        color: white;
        border-radius: 10px;
        font-weight: 600;
        padding: 0.6rem 1.2rem;
        border: none;
        box-shadow: 0 4px 12px rgba(43, 108, 176, 0.3);
        transition: all 0.3s ease;
    }
    div.stButton > button:hover {
        background: linear-gradient(135deg, #3182ce 0%, #2b6cb0 100%);
        box-shadow: 0 6px 16px rgba(43, 108, 176, 0.4);
        transform: translateY(-1px);
    }
    #MainMenu
