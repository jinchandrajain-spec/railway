import streamlit as st
import mysql.connector
import pandas as pd
import datetime
import threading
import time
import random
import plotly.express as px
import plotly.graph_objects as go
import streamlit.components.v1 as components

# --- Database Configurations ---
HOST = "localhost"
USER = "root"
PASSWORD = "Jinchandra@02"
PORT = 3306
DATABASE = "railway_reservation_db"

def get_db_connection():
    return mysql.connector.connect(
        host=HOST,
        user=USER,
        password=PASSWORD,
        port=PORT,
        database=DATABASE
    )

def run_query(query, params=None, fetch=True):
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    cursor.execute(query, params or ())
    result = None
    if fetch:
        result = cursor.fetchall()
    conn.commit()
    cursor.close()
    conn.close()
    return result

def call_proc(proc_name, args):
    conn = get_db_connection()
    cursor = conn.cursor()
    result = cursor.callproc(proc_name, args)
    conn.commit()
    cursor.close()
    conn.close()
    return result

def format_seat(coach_type, seat_num):
    if seat_num <= 0: return "WL"
    
    is_chair_car = any(x in coach_type for x in ['Chair', 'Exec'])
    spc = 70 if is_chair_car else 72
    coach_idx = (seat_num - 1) // spc
    coach_seat_num = ((seat_num - 1) % spc) + 1
    
    if is_chair_car:
        prefix = "C"
        rel_idx = coach_idx + 1
    else:
        if coach_idx < 10:
            prefix = "S"
            rel_idx = coach_idx + 1
        elif coach_idx < 15:
            prefix = "B"
            rel_idx = coach_idx - 9
        else:
            prefix = "A"
            rel_idx = coach_idx - 14
            
    return f"{prefix}{rel_idx}-{coach_seat_num} ({coach_type})"

# --- Railway Announcement System ---
def queue_announcement(event_type, details=""):
    """Queue a railway station announcement for playback on next render."""
    messages = {
        "login": "Welcome to Bharat Express. Login successful. We wish you a pleasant experience.",
        "booking": f"Attention please. Your ticket has been successfully booked. {details}We wish you a pleasant journey.",
        "cancellation": "Attention please. Your ticket has been cancelled successfully. The refund process has been initiated.",
        "train_added": f"Attention please. A new train, {details}, has been added to the Bharat Express Railway System.",
        "search": "Train search completed. Available trains are displayed on your screen.",
    }
    icons = {"login": "\U0001f44b", "booking": "\U0001f3ab", "cancellation": "\u274c", "train_added": "\U0001f686", "search": "\U0001f50d"}
    titles = {"login": "Welcome Aboard", "booking": "Booking Confirmed", "cancellation": "Ticket Cancelled", "train_added": "Fleet Updated", "search": "Search Complete"}
    colors = {"login": "#1565C0", "booking": "#2E7D32", "cancellation": "#D32F2F", "train_added": "#1565C0", "search": "#FF8F00"}
    st.session_state['pending_announcement'] = {
        'text': messages.get(event_type, "Attention please."),
        'icon': icons.get(event_type, "\U0001f514"),
        'title': titles.get(event_type, "Announcement"),
        'color': colors.get(event_type, "#1565C0"),
    }

def render_pending_announcement():
    """Check for queued announcements and render toast + audio."""
    if not st.session_state.get('pending_announcement'):
        return
    ann = st.session_state.pop('pending_announcement')
    is_muted = st.session_state.get('audio_muted', False)
    volume = st.session_state.get('audio_volume', 70) / 100.0
    safe_text = ann['text'].replace("'", "\\'").replace('"', '\\"')

    # Render CSS-animated toast notification (always shown, even if muted)
    st.markdown(f"""
    <div style="position:fixed; top:20px; right:20px; z-index:999999;
        background:white; border-radius:14px; padding:16px 20px;
        box-shadow:0 8px 30px rgba(0,0,0,0.15); display:flex; align-items:center; gap:14px;
        max-width:440px; border-left:5px solid {ann['color']};
        animation: toast-slide-in 0.5s ease-out, toast-fade-out 0.6s ease-in 7s forwards;">
        <div style="font-size:28px;">{ann['icon']}</div>
        <div style="flex:1;">
            <div style="font-weight:700; font-size:14px; color:#0B1F3A; font-family:'Outfit',sans-serif;">{ann['title']}</div>
            <div style="font-size:12px; color:#64748B; margin-top:3px; line-height:1.4;">{ann['text']}</div>
        </div>
        <div style="font-size:20px; animation: pulse-speaker 0.6s infinite;">\U0001f50a</div>
    </div>
    """, unsafe_allow_html=True)

    if is_muted:
        return

    # Inject audio via invisible component (chime + speech synthesis)
    components.html(f"""
    <script>
    (function() {{
        var vol = {volume};
        var ctx = new (window.AudioContext || window.webkitAudioContext)();
        if (ctx.state === 'suspended') ctx.resume();

        function playChime() {{
            return new Promise(function(resolve) {{
                var notes = [880, 660];
                var i = 0;
                function playNote() {{
                    if (i >= notes.length) {{ resolve(); return; }}
                    var osc = ctx.createOscillator();
                    var gain = ctx.createGain();
                    osc.type = 'sine';
                    osc.frequency.value = notes[i];
                    gain.gain.value = vol * 0.3;
                    osc.connect(gain);
                    gain.connect(ctx.destination);
                    var t = ctx.currentTime;
                    osc.start(t);
                    gain.gain.exponentialRampToValueAtTime(0.001, t + 0.7);
                    osc.stop(t + 0.7);
                    i++;
                    setTimeout(playNote, 380);
                }}
                playNote();
            }});
        }}

        function speak(text) {{
            return new Promise(function(resolve) {{
                var synth = window.parent.speechSynthesis || window.speechSynthesis;
                if (!synth) {{ resolve(); return; }}
                synth.cancel();
                var u = new SpeechSynthesisUtterance(text);
                u.rate = 0.88; u.pitch = 1.0; u.volume = vol; u.lang = 'en-IN';
                u.onend = resolve; u.onerror = resolve;
                synth.speak(u);
            }});
        }}

        playChime().then(function() {{
            return new Promise(function(r) {{ setTimeout(r, 450); }});
        }}).then(function() {{
            return speak("{safe_text}");
        }});
    }})();
    </script>
    """, height=0)

# --- Background Simulator ---
# Simulator disabled by user request
@st.cache_resource
def start_simulation():
    return True

start_simulation()

# --- Page Setup ---
st.set_page_config(
    page_title="Bharat Express - Railway Reservation Management System",
    page_icon="🚆",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Global CSS Injection ---
st.markdown("""
<style>
/* Import Inter, Outfit, and Material Symbols Fonts */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Outfit:wght@400;500;600;700&family=Material+Symbols+Rounded:opsz,wght,FILL,GRAD@24,400,0,0&display=swap');

/* Apply typography — exclude material-symbols spans so the sidebar toggle icon renders */
html, body, [class*="css"], [role="class"], p, div, button, input, select, textarea {
    font-family: 'Inter', sans-serif !important;
}

/* Ensure the Material Symbols icon on the sidebar toggle renders correctly */
.material-symbols-rounded,
[data-testid="collapsedControl"] span,
[data-testid="stSidebarCollapsedControl"] span,
button[data-testid="baseButton-header"] span {
    font-family: 'Material Symbols Rounded' !important;
    font-size: 24px !important;
    color: #0B1F3A !important;
    -webkit-font-feature-settings: 'liga' !important;
    font-feature-settings: 'liga' !important;
}

/* Background layout */
.stApp {
    background-color: #F5F7FA !important;
}

/* Hide standard Streamlit footer and main menu */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
.block-container {
    padding-top: 1rem !important;
    padding-bottom: 2rem !important;
}

/* Sidebar Custom Styling */
[data-testid="stSidebar"] {
    background-color: #0B1F3A !important;
    border-right: 1px solid rgba(255, 255, 255, 0.1) !important;
}
[data-testid="stSidebar"] * {
    color: #E2E8F0 !important;
}
[data-testid="stSidebar"] h2 {
    font-family: 'Outfit', sans-serif !important;
}
[data-testid="stSidebar"] button {
    background-color: transparent !important;
    border: none !important;
    color: #94A3B8 !important;
    text-align: left !important;
    font-size: 15px !important;
    font-weight: 500 !important;
    padding: 10px 16px !important;
    border-radius: 12px !important;
    justify-content: flex-start !important;
    transition: all 0.2s ease !important;
    margin-bottom: 4px !important;
    width: 100% !important;
}
[data-testid="stSidebar"] button:hover {
    background-color: rgba(255, 255, 255, 0.08) !important;
    color: white !important;
}

/* Hide specific top-level Streamlit controls but keep sidebar toggle */
.stDeployButton, [data-testid="stToolbar"], [data-testid="stDecoration"] {
    display: none !important;
}

/* Style active navigation button */
[data-testid="stSidebar"] button.active-nav-btn {
    background-color: #1565C0 !important;
    color: white !important;
    font-weight: 600 !important;
    box-shadow: 0 4px 12px rgba(21, 101, 192, 0.3) !important;
}

/* Top Sticky Header */
.top-nav {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: linear-gradient(135deg, #0B1F3A 0%, #11284A 100%);
    backdrop-filter: blur(10px);
    padding: 14px 28px;
    border-radius: 18px;
    margin-bottom: 24px;
    border: 1px solid rgba(255, 255, 255, 0.08);
    box-shadow: 0 6px 20px rgba(11, 31, 58, 0.15);
    color: white;
}
.top-nav-left {
    display: flex;
    align-items: center;
    gap: 12px;
}
.top-nav-logo {
    font-size: 26px;
    filter: drop-shadow(0 2px 6px rgba(255, 193, 7, 0.4));
}
.top-nav-title {
    font-family: 'Outfit', sans-serif !important;
    font-weight: 700;
    font-size: 20px;
    letter-spacing: 0.5px;
    background: linear-gradient(135deg, #FFFFFF 0%, #FFC107 100%);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.top-nav-right {
    display: flex;
    align-items: center;
    gap: 22px;
}
.top-nav-time {
    font-size: 13px;
    color: #94A3B8;
    font-weight: 500;
}
.top-nav-avatar {
    width: 34px;
    height: 34px;
    background: linear-gradient(135deg, #1565C0, #0B1F3A);
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 600;
    font-size: 13px;
    border: 2px solid #FFC107;
    box-shadow: 0 3px 8px rgba(0,0,0,0.2);
    color: white;
}

/* Custom Cards */
.custom-card {
    background-color: white;
    padding: 24px;
    border-radius: 18px;
    box-shadow: 0 8px 24px rgba(149, 157, 165, 0.04);
    border: 1px solid #E2E8F0;
    margin-bottom: 20px;
    transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}
.custom-card-header {
    font-family: 'Outfit', sans-serif !important;
    font-size: 18px;
    font-weight: 600;
    color: #0B1F3A;
    margin-bottom: 16px;
    border-bottom: 1px solid #F1F5F9;
    padding-bottom: 8px;
}

/* Metrics Dashboard grid */
.metrics-grid {
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 16px;
    margin-bottom: 24px;
}
.dashboard-metric-card {
    background: white;
    padding: 20px;
    border-radius: 18px;
    border: 1px solid #E2E8F0;
    box-shadow: 0 4px 15px rgba(0,0,0,0.01);
    position: relative;
    overflow: hidden;
    transition: all 0.3s ease;
}
.dashboard-metric-card:hover {
    transform: translateY(-3px);
    box-shadow: 0 10px 25px rgba(0,0,0,0.06);
}
.dashboard-metric-card::before {
    content: "";
    position: absolute;
    top: 0;
    left: 0;
    width: 5px;
    height: 100%;
    background: #1565C0;
}
.metric-card-1::before { background: linear-gradient(to bottom, #1565C0, #0B1F3A); }
.metric-card-2::before { background: linear-gradient(to bottom, #2E7D32, #4CAF50); }
.metric-card-3::before { background: linear-gradient(to bottom, #FFC107, #FF9800); }
.metric-card-4::before { background: linear-gradient(to bottom, #9C27B0, #E91E63); }
.metric-card-5::before { background: linear-gradient(to bottom, #00BCD4, #009688); }

.metric-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
}
.metric-title {
    color: #64748B;
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
.metric-icon-box {
    font-size: 18px;
    width: 32px;
    height: 32px;
    background: #F1F5F9;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
}
.metric-value-box {
    display: flex;
    align-items: baseline;
    gap: 8px;
}
.metric-val {
    font-family: 'Outfit', sans-serif !important;
    font-size: 24px;
    font-weight: 700;
    color: #0B1F3A;
}
.metric-trend {
    font-size: 11px;
    font-weight: 600;
}
.trend-up { color: #2E7D32; }

/* Interactive Steps */
.step-indicator-container {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 24px;
    background: white;
    padding: 16px 24px;
    border-radius: 14px;
    border: 1px solid #E2E8F0;
}
.step-indicator-node {
    display: flex;
    flex-direction: column;
    align-items: center;
    flex: 1;
}
.step-indicator-num {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background-color: #F1F5F9;
    color: #64748B;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 700;
    font-size: 12px;
    border: 2px solid #E2E8F0;
    margin-bottom: 6px;
    transition: all 0.3s ease;
}
.step-indicator-node.active .step-indicator-num {
    background-color: #1565C0;
    color: white;
    border-color: #1565C0;
    box-shadow: 0 0 0 3px rgba(21, 101, 192, 0.2);
}
.step-indicator-node.completed .step-indicator-num {
    background-color: #2E7D32;
    color: white;
    border-color: #2E7D32;
}
.step-indicator-text {
    font-size: 11px;
    font-weight: 600;
    color: #64748B;
}
.step-indicator-node.active .step-indicator-text {
    color: #0B1F3A;
}
.step-indicator-line {
    flex: 1.5;
    height: 2px;
    background-color: #E2E8F0;
    margin-bottom: 18px;
}
.step-indicator-line.completed-line {
    background-color: #2E7D32;
}

/* Premium Train Cards */
.train-card {
    background: white;
    border-radius: 18px;
    padding: 20px;
    margin-bottom: 16px;
    border: 1px solid #E2E8F0;
    box-shadow: 0 4px 12px rgba(0,0,0,0.01);
    transition: all 0.3s ease;
}
.train-card:hover {
    box-shadow: 0 8px 20px rgba(0,0,0,0.05);
    border-color: #1565C0;
    transform: translateY(-1px);
}
.train-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 14px;
    border-bottom: 1px solid #F1F5F9;
    padding-bottom: 10px;
}
.train-name-num {
    display: flex;
    align-items: center;
    gap: 10px;
}
.train-name {
    font-family: 'Outfit', sans-serif !important;
    font-size: 17px;
    font-weight: 700;
    color: #0B1F3A;
}
.train-number-badge {
    background: #E0F2FE;
    color: #0369A1;
    font-size: 11px;
    font-weight: 700;
    padding: 2px 8px;
    border-radius: 20px;
}
.train-duration-badge {
    background: #F1F5F9;
    color: #475569;
    font-size: 11px;
    font-weight: 600;
    padding: 2px 8px;
    border-radius: 20px;
}
.train-route-timeline {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 14px;
}
.station-node {
    flex: 1;
}
.station-node.destination {
    text-align: right;
}
.station-time {
    font-size: 18px;
    font-weight: 700;
    color: #0B1F3A;
}
.station-name {
    font-size: 13px;
    color: #64748B;
    font-weight: 500;
}
.route-line-container {
    flex: 1.8;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 0 16px;
}
.route-line {
    width: 100%;
    height: 2px;
    background: #CBD5E1;
    position: relative;
}
.route-line::before, .route-line::after {
    content: "";
    position: absolute;
    width: 6px;
    height: 6px;
    background: #1565C0;
    border-radius: 50%;
    top: -2px;
}
.route-line::before { left: 0; }
.route-line::after { right: 0; }
.route-icon {
    font-size: 14px;
    margin-top: -10px;
    background: white;
    padding: 0 6px;
    color: #1565C0;
}
.train-card-footer {
    display: flex;
    justify-content: space-between;
    align-items: center;
    background: #F8FAFC;
    padding: 10px 16px;
    border-radius: 12px;
}
.train-price-box {
    display: flex;
    flex-direction: column;
}
.train-price-label {
    font-size: 10px;
    color: #64748B;
    font-weight: 600;
    text-transform: uppercase;
}
.train-price {
    font-size: 18px;
    font-weight: 700;
    color: #2E7D32;
}
.train-avail-box {
    font-size: 13px;
    font-weight: 600;
    color: #475569;
}
.train-avail-green { color: #2E7D32; font-weight: 700; }

/* Custom Digital Ticket Design */
.ticket-wrapper {
    background: white;
    border-radius: 18px;
    border: 1px solid #E2E8F0;
    box-shadow: 0 10px 30px rgba(0,0,0,0.04);
    overflow: hidden;
    margin-bottom: 20px;
    max-width: 540px;
    margin-left: auto;
    margin-right: auto;
}
.ticket-header {
    background: linear-gradient(135deg, #0B1F3A 0%, #1565C0 100%);
    color: white;
    padding: 20px 24px;
    text-align: center;
    border-bottom: 2px dashed #E2E8F0;
    position: relative;
}
.ticket-header::before, .ticket-header::after {
    content: "";
    position: absolute;
    width: 16px;
    height: 16px;
    background: #F5F7FA;
    border-radius: 50%;
    bottom: -8px;
    z-index: 10;
}
.ticket-header::before { left: -8px; }
.ticket-header::after { right: -8px; }

.ticket-pnr-badge {
    background: #FFC107;
    color: #0B1F3A;
    font-weight: 800;
    font-size: 13px;
    padding: 4px 14px;
    border-radius: 20px;
    display: inline-block;
    margin-top: 8px;
    letter-spacing: 0.5px;
}
.ticket-body {
    padding: 24px;
}
.ticket-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin-bottom: 20px;
}
.ticket-field {
    display: flex;
    flex-direction: column;
}
.ticket-label {
    font-size: 10px;
    color: #94A3B8;
    text-transform: uppercase;
    font-weight: 600;
    letter-spacing: 0.5px;
    margin-bottom: 2px;
}
.ticket-value {
    font-size: 14px;
    color: #0B1F3A;
    font-weight: 600;
}
.ticket-barcode-box {
    border-top: 1px dashed #E2E8F0;
    padding-top: 16px;
    text-align: center;
}
.ticket-qr-container {
    display: flex;
    justify-content: center;
    align-items: center;
    margin-top: 10px;
}

/* Dynamic visual Seat Selection Layout */
.seat-node {
    text-align: center;
    border-radius: 8px;
    padding: 8px 4px;
    font-size: 12px;
    font-weight: 600;
    margin-bottom: 8px;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    min-height: 44px;
}
.seat-booked {
    background-color: #EF4444 !important;
    color: white !important;
    border: 1px solid #DC2626;
}

/* Beautiful custom buttons */
div.stButton > button {
    border-radius: 12px !important;
    font-weight: 500 !important;
    transition: all 0.2s ease-in-out !important;
}

/* Style normal submit buttons as primary actions */
div.stButton > button[kind="primary"] {
    background-color: #1565C0 !important;
    color: white !important;
    border: 1px solid #1565C0 !important;
    box-shadow: 0 4px 12px rgba(21, 101, 192, 0.2) !important;
}
div.stButton > button[kind="primary"]:hover {
    background-color: #0D47A1 !important;
    border-color: #0D47A1 !important;
    transform: translateY(-1px);
}

/* Railway Announcement Toast Animations */
@keyframes toast-slide-in {
    from { transform: translateX(120%); opacity: 0; }
    to { transform: translateX(0); opacity: 1; }
}
@keyframes toast-fade-out {
    from { opacity: 1; transform: translateX(0); }
    to { opacity: 0; transform: translateX(40px); visibility: hidden; }
}
@keyframes pulse-speaker {
    0%, 100% { transform: scale(1); opacity: 1; }
    50% { transform: scale(1.25); opacity: 0.7; }
}

/* Explicit Light Theme Overrides for Text Readability */
.stTextInput label, .stNumberInput label, .stSelectbox label {
    color: #1E1E1E !important;
    font-weight: 600 !important;
}
.stTextInput input, .stNumberInput input, .stSelectbox div[role="button"] {
    color: #1E1E1E !important;
    background-color: #FFFFFF !important;
    border: 1px solid #CBD5E1 !important;
}
.stTextInput input:focus, .stNumberInput input:focus {
    border-color: #1565C0 !important;
    box-shadow: 0 0 0 1px #1565C0 !important;
}

/* Ensure inside buttons (like + / - and eye icon) are visible on white input */
.stTextInput button, .stNumberInput button {
    background-color: transparent !important;
    color: #475569 !important;
}
.stTextInput button svg, .stNumberInput button svg,
.stNumberInput [data-testid="stNumberInputStepUp"] svg,
.stNumberInput [data-testid="stNumberInputStepDown"] svg {
    fill: #475569 !important;
    stroke: #475569 !important;
    color: #475569 !important;
}

/* Aggressively force dark text on white backgrounds for ALL dropdown/selectbox menus */
div[data-baseweb="select"],
div[data-baseweb="select"] > div {
    background-color: #FFFFFF !important;
    color: #1E1E1E !important;
    border-color: #CBD5E1 !important;
}
div[data-baseweb="select"] span,
div[data-baseweb="select"] input {
    color: #1E1E1E !important;
}
div[data-baseweb="select"] svg {
    fill: #475569 !important;
}
div[data-baseweb="popover"],
div[data-baseweb="popover"] ul,
div[data-baseweb="popover"] ul[role="listbox"],
div[data-baseweb="popover"] li,
div[data-baseweb="popover"] li[role="option"] {
    background-color: #FFFFFF !important;
    color: #1E1E1E !important;
}
div[data-baseweb="popover"] li[role="option"]:hover,
div[data-baseweb="popover"] li[aria-selected="true"] {
    background-color: #E8F0FE !important;
    color: #1E1E1E !important;
}
div[data-baseweb="popover"] * {
    color: #1E1E1E !important;
}
</style>
""", unsafe_allow_html=True)

# --- Session State Setup ---
if 'logged_in' not in st.session_state:
    st.session_state['logged_in'] = False
if 'username' not in st.session_state:
    st.session_state['username'] = ''
if 'role' not in st.session_state:
    st.session_state['role'] = ''
if 'passenger_id' not in st.session_state:
    st.session_state['passenger_id'] = None
if 'active_tab' not in st.session_state:
    st.session_state['active_tab'] = 'Dashboard'
if 'selected_seat' not in st.session_state:
    st.session_state['selected_seat'] = None
if 'pending_announcement' not in st.session_state:
    st.session_state['pending_announcement'] = None
if 'audio_muted' not in st.session_state:
    st.session_state['audio_muted'] = False
if 'audio_volume' not in st.session_state:
    st.session_state['audio_volume'] = 70

# Constants
STATIONS = ["Mumbai", "Surat", "Vadodara", "Kota", "New Delhi", "Ratnagiri", "Madgaon", "Mangaluru", "Kozhikode", "Thiruvananthapuram", "Gandhinagar", "Pune", "Karmali"]

# --- Sidebar UI ---
st.sidebar.markdown("""
<div style="text-align: center; margin-top: 15px; margin-bottom: 25px;">
    <span style="font-size: 46px; filter: drop-shadow(0 4px 8px rgba(0,0,0,0.3));">🚆</span>
    <h2 style="color: white; font-family: 'Outfit', sans-serif; font-size: 21px; margin-top: 8px; font-weight: 700; letter-spacing: 0.5px; margin-bottom: 2px;">Bharat Express</h2>
    <p style="color: #64748B; font-size: 11px; font-weight: 600; letter-spacing: 1px; text-transform: uppercase; margin-top: 0px;">HQ Controller</p>
</div>
""", unsafe_allow_html=True)

if not st.session_state['logged_in']:
    st.sidebar.info("Please Login/Register to access the platform.")
    choice = "Login/Register"
else:
    # Sidebar navigation links
    nav_menu = [
        {"name": "Dashboard"},
        {"name": "Book Ticket"},
        {"name": "My Bookings"},
        {"name": "Search Trains"},
        {"name": "Analytics"},
        {"name": "Profile"},
        {"name": "Settings"},
        {"name": "Logout"}
    ]
    
    for item in nav_menu:
        # Prepend a border separator before Logout
        if item["name"] == "Logout":
            st.sidebar.markdown("<hr style='border-color: rgba(255,255,255,0.08); margin: 15px 0;'/>", unsafe_allow_html=True)
        
        is_active = st.session_state['active_tab'] == item["name"]
        
        # Inject CSS to make the active nav button blue
        if is_active:
            st.markdown(f"""
            <style>
            button[key="nav_btn_{item['name']}"] {{
                background-color: #1565C0 !important;
                color: white !important;
                font-weight: 600 !important;
                box-shadow: 0 4px 12px rgba(21, 101, 192, 0.25) !important;
            }}
            </style>
            """, unsafe_allow_html=True)
            
        if st.sidebar.button(f"{item['name']}", key=f"nav_btn_{item['name']}", use_container_width=True):
            if item["name"] == "Logout":
                st.session_state['logged_in'] = False
                st.session_state['username'] = ''
                st.session_state['role'] = ''
                st.session_state['passenger_id'] = None
                st.session_state['active_tab'] = 'Dashboard'
                st.rerun()
            else:
                st.session_state['active_tab'] = item["name"]
                st.rerun()
                
    choice = st.session_state['active_tab']

# --- Top Header Render ---
time_str = datetime.datetime.now().strftime('%A, %b %d, %Y | %H:%M')
user_letter = st.session_state['username'][0].upper() if st.session_state['username'] else "?"
role_label = st.session_state['role'] if st.session_state['role'] else "Guest"

st.markdown(f"""
<div class="top-nav">
    <div class="top-nav-left">
        <span class="top-nav-logo">🚆</span>
        <span class="top-nav-title">Bharat Express Portal</span>
    </div>
    <div class="top-nav-right">
        <span class="top-nav-time">🕒 {time_str}</span>
        <div class="top-nav-avatar" title="{st.session_state['username']} ({role_label})">{user_letter}</div>
    </div>
</div>
""", unsafe_allow_html=True)

# --- Render any pending railway announcements ---
render_pending_announcement()

# Helper for active styling of selected seat
if st.session_state.get('selected_seat'):
    sel_num = st.session_state['selected_seat']
    st.markdown(f"""
    <style>
    button[key="seat_{sel_num}"] {{
        background-color: #1565C0 !important; /* Royal Blue */
        border-color: #0D47A1 !important;
        color: white !important;
    }}
    </style>
    """, unsafe_allow_html=True)

# ----------------- Navigation Routers -----------------

if choice == "Login/Register":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Portal Access Gateway</h2></div>", unsafe_allow_html=True)
    
    login_tab, register_tab = st.tabs(["🔒 Secure Login", "📝 Create Account"])
    
    with login_tab:
        st.markdown("<div style='height:15px;'></div>", unsafe_allow_html=True)
        log_username = st.text_input("Username", key="log_user")
        log_password = st.text_input("Password", type="password", key="log_pass")
        if st.button("Authenticate", type="primary"):
            res = run_query("SELECT Role FROM UserLogin WHERE Username=%s AND Password=%s", (log_username, log_password))
            if res:
                st.session_state['logged_in'] = True
                st.session_state['username'] = log_username
                st.session_state['role'] = res[0]['Role']
                if res[0]['Role'] == 'Passenger':
                    p_res = run_query("SELECT PassengerID FROM Passenger WHERE Username=%s", (log_username,))
                    if p_res:
                        st.session_state['passenger_id'] = p_res[0]['PassengerID']
                st.success("Successfully logged in!")
                st.session_state['active_tab'] = 'Dashboard'
                queue_announcement('login')
                st.rerun()
            else:
                st.error("Invalid credentials. Please verify your details.")
                
    with register_tab:
        st.markdown("<div style='height:15px;'></div>", unsafe_allow_html=True)
        col1, col2 = st.columns(2)
        with col1:
            reg_name = st.text_input("Full Name")
            reg_age = st.number_input("Age", min_value=1, max_value=120, value=25)
            reg_gender = st.selectbox("Gender", ["Male", "Female", "Other"])
            reg_mobile = st.text_input("Mobile Number")
        with col2:
            reg_email = st.text_input("Email Address")
            reg_id_proof = st.text_input("ID Proof Document Number")
            reg_username = st.text_input("Choose Username")
            reg_password = st.text_input("Choose Password", type="password")
            
        if st.button("Complete Registration", type="primary"):
            if not reg_username or not reg_password:
                st.error("Username and Password are required.")
            else:
                try:
                    call_proc('RegisterPassenger', (reg_name, reg_age, reg_gender, reg_mobile, reg_email, reg_id_proof, reg_username, reg_password))
                    st.success("Registration successful! Please proceed to the Login tab.")
                except Exception as e:
                    st.error(f"Error during registration: {e}")

elif choice == "Dashboard":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Control Center Overview</h2></div>", unsafe_allow_html=True)
    
    # 1. Fetch Metrics Data
    t_count = run_query("SELECT COUNT(*) as C FROM Train")[0]['C']
    b_count = run_query("SELECT COUNT(*) as C FROM Reservation WHERE ReservationStatus='Confirmed'")[0]['C']
    rev_res = run_query("SELECT SUM(FareAmount) as Total FROM Ticket WHERE PaymentStatus='Paid' AND BookingDate = CURDATE()")
    revenue = rev_res[0]['Total'] if rev_res and rev_res[0]['Total'] is not None else 0
    u_count = run_query("SELECT COUNT(*) as C FROM UserLogin")[0]['C']
    s_res = run_query("SELECT SUM(TotalSeats) as S FROM Train")
    total_seats = s_res[0]['S'] if s_res and s_res[0]['S'] is not None else 0
    avail_seats = max(0, total_seats - b_count)
    
    # 2. Render metric cards using modern CSS grid
    st.markdown(f"""
    <div class="metrics-grid">
        <div class="dashboard-metric-card metric-card-1">
            <div class="metric-header">
                <span class="metric-title">Total Trains</span>
                <span class="metric-icon-box">🚆</span>
            </div>
            <div class="metric-value-box">
                <span class="metric-val">{t_count}</span>
            </div>
        </div>
        <div class="dashboard-metric-card metric-card-2">
            <div class="metric-header">
                <span class="metric-title">Available Seats</span>
                <span class="metric-icon-box">💺</span>
            </div>
            <div class="metric-value-box">
                <span class="metric-val">{avail_seats}</span>
            </div>
        </div>
        <div class="dashboard-metric-card metric-card-3">
            <div class="metric-header">
                <span class="metric-title">Total Bookings</span>
                <span class="metric-icon-box">🎫</span>
            </div>
            <div class="metric-value-box">
                <span class="metric-val">{b_count}</span>
            </div>
        </div>
        <div class="dashboard-metric-card metric-card-4">
            <div class="metric-header">
                <span class="metric-title">Daily Revenue</span>
                <span class="metric-icon-box">₹</span>
            </div>
            <div class="metric-value-box">
                <span class="metric-val">₹{int(revenue):,}</span>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)
    
    # Quick PNR Lookup tool inside Dashboard
    pnr_col1, pnr_col2 = st.columns([2, 1])
    with pnr_col1:
        st.markdown("""
        <div class="custom-card">
            <div class="custom-card-header">🔍 Quick PNR Tracker</div>
            <p style="color:#64748B; font-size:13px; margin-top:-8px; margin-bottom:15px;">Check status and details of your train reservation directly using your unique code.</p>
        </div>
        """, unsafe_allow_html=True)
        # Use st.text_input inside card area
        pnr_input = st.text_input("Enter PNR Number (e.g. 129511)", label_visibility="collapsed", placeholder="Enter numeric PNR (e.g. 129511)")
        if pnr_input:
            if pnr_input.isdigit() and len(pnr_input) > 5:
                parsed_res_id = int(pnr_input[5:])
                res = run_query(
                    "SELECT r.ReservationStatus, r.SeatNumber, r.JourneyDate, r.BoardingStation, r.DropOffStation, r.BerthPreference, r.MealOption, r.CoachType, t.TrainName, t.TrainNumber, tk.FareAmount "
                    "FROM Reservation r JOIN Train t ON r.TrainID = t.TrainID "
                    "JOIN Ticket tk ON r.ReservationID = tk.ReservationID WHERE r.ReservationID=%s", (parsed_res_id,)
                )
                if res:
                    info = res[0]
                    st.success(f"PNR {info['TrainNumber']}{parsed_res_id} - Booking Status: {info['ReservationStatus']}")
                    st.write(f"**Train:** {info['TrainName']} ({info['TrainNumber']})")
                    st.write(f"**Route:** {info['BoardingStation']} to {info['DropOffStation']} on {info['JourneyDate']}")
                    st.write(f"**Seat Detail:** {format_seat(info['CoachType'], info['SeatNumber'])}")
                else:
                    st.error("No record found matching this PNR.")
            else:
                st.error("Please enter a valid numeric PNR.")
                
    with pnr_col2:
        st.markdown(f"""
        <div class="custom-card" style="text-align: center; background: linear-gradient(135deg, #1565C0 0%, #0B1F3A 100%); color: white;">
            <span style="font-size: 40px;">👤</span>
            <h3 style="margin-top: 10px; margin-bottom: 2px; font-family: 'Outfit'; font-size:18px;">Welcome, {st.session_state['username']}!</h3>
            <p style="opacity: 0.8; font-size: 13px;">Logged in as: <b>{st.session_state['role']}</b></p>
        </div>
        """, unsafe_allow_html=True)
    
    # 3. Role Specific dashboard elements
    if st.session_state['role'] == 'Admin':
        st.markdown("<h3 style='color:#0B1F3A; font-family:\"Outfit\"; margin-top:20px;'>Admin Operations Console</h3>", unsafe_allow_html=True)
        admin_tabs = st.tabs(["🚆 Manage Fleet", "💺 Dynamic Occupancy", "📊 Summaries", "📁 Passenger Manifest"])
        
        with admin_tabs[0]:
            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
            col1, col2 = st.columns(2)
            with col1:
                t_name = st.text_input("Train Name", placeholder="e.g. Rajdhani Express")
                t_number = st.text_input("Train Number", placeholder="e.g. 12951")
                t_src = st.selectbox("Source Station", STATIONS, key="admin_t_src")
                t_dest = st.selectbox("Destination Station", STATIONS, key="admin_t_dest")
            with col2:
                t_dept = st.time_input("Departure Time", datetime.time(17, 0))
                t_arr = st.time_input("Arrival Time", datetime.time(8, 30))
                t_seats = st.number_input("Total Seating Capacity", min_value=1, value=1296)
                
            if st.button("Add Train to Fleet", type="primary"):
                try:
                    call_proc('AddTrain', (t_name, t_number, t_src, t_dest, t_dept.strftime('%H:%M:%S'), t_arr.strftime('%H:%M:%S'), t_seats))
                    st.success(f"Train {t_name} successfully added to the system!")
                    queue_announcement('train_added', t_name)
                    st.rerun()
                except Exception as e:
                    st.error(f"Error executing command: {e}")
                    
        with admin_tabs[1]:
            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
            avail_data = run_query("SELECT TrainID, TrainName, TrainNumber, TotalSeats FROM Train")
            if avail_data:
                for t in avail_data:
                    booked = run_query("SELECT COUNT(*) as C FROM Reservation WHERE TrainID=%s AND ReservationStatus='Confirmed'", (t['TrainID'],))
                    c = booked[0]['C'] if booked else 0
                    left = max(0, t['TotalSeats'] - c)
                    st.write(f"**{t['TrainName']} ({t['TrainNumber']})**")
                    st.write(f"Occupied: {c} | Available: {left} / {t['TotalSeats']} seats")
                    st.progress(min(1.0, c / t['TotalSeats']) if t['TotalSeats'] > 0 else 0.0)
                    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
                    
        with admin_tabs[2]:
            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
            daily_res = run_query("SELECT JourneyDate, COUNT(*) as TotalBookings FROM Reservation GROUP BY JourneyDate ORDER BY JourneyDate DESC")
            if daily_res:
                st.dataframe(pd.DataFrame(daily_res), use_container_width=True)
            else:
                st.info("No bookings recorded yet.")
                
        with admin_tabs[3]:
            st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
            all_trains = run_query("SELECT TrainID, TrainName FROM Train")
            if all_trains:
                tr_opts = {t['TrainName']: t['TrainID'] for t in all_trains}
                sel_tr = st.selectbox("Select Train", list(tr_opts.keys()), key="manifest_sel_tr")
                sel_dt = st.date_input("Select Journey Date", key="manifest_sel_dt")
                if st.button("Generate Manifest", type="primary"):
                    res_set = run_query(
                        "SELECT p.PassengerName, p.Age, p.Gender, r.SeatNumber, r.CoachType, r.BerthPreference, r.MealOption "
                        "FROM Reservation r JOIN Passenger p ON r.PassengerID = p.PassengerID "
                        "WHERE r.TrainID = %s AND r.JourneyDate = %s AND r.ReservationStatus = 'Confirmed' "
                        "ORDER BY r.SeatNumber",
                        (tr_opts[sel_tr], sel_dt.strftime('%Y-%m-%d'))
                    )
                    if res_set:
                        st.dataframe(pd.DataFrame(res_set), use_container_width=True)
                    else:
                        st.info("No passengers found for the specified train and journey date.")
                        
    elif st.session_state['role'] == 'Passenger':
        st.markdown("<h3 style='color:#0B1F3A; font-family:\"Outfit\"; margin-top:20px;'>Your Recent Travel History</h3>", unsafe_allow_html=True)
        history = run_query(
            "SELECT t.TrainNumber, r.ReservationID, t.TrainName, r.JourneyDate, r.BoardingStation, r.DropOffStation, r.CoachType, r.BerthPreference, r.MealOption, r.SeatNumber, r.ReservationStatus "
            "FROM Reservation r JOIN Train t ON r.TrainID = t.TrainID "
            "WHERE r.PassengerID=%s ORDER BY r.JourneyDate DESC", 
            (st.session_state['passenger_id'],)
        )
        if history:
            for h in history:
                h['PNR'] = f"{h['TrainNumber']}{h['ReservationID']}"
                h['Seat'] = format_seat(h['CoachType'], h['SeatNumber'])
                del h['TrainNumber']
                del h['ReservationID']
                del h['SeatNumber']
                del h['CoachType']
            df = pd.DataFrame(history)
            df.index = df.index + 1
            st.dataframe(df, use_container_width=True)
        else:
            st.info("You haven't booked any tickets yet. Click 'Book Ticket' on the sidebar to get started.")

elif choice == "Book Ticket":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Secure Ticket Booking Portal</h2></div>", unsafe_allow_html=True)
    
    if not st.session_state['logged_in'] or st.session_state['role'] != 'Passenger':
        st.warning("Only registered Passenger accounts can book train tickets. Please log in or register.")
    else:
        if 'booking_step' not in st.session_state:
            st.session_state['booking_step'] = 1
            st.session_state['blocked_res_ids'] = []
            st.session_state['tatkal_suggested'] = False
            
        step = st.session_state['booking_step']
        
        # Step Wizard indicator layout
        step_class1 = "completed" if step > 1 else ("active" if step == 1 else "")
        step_class2 = "completed" if step > 2 else ("active" if step == 2 else "")
        step_class3 = "completed" if step > 3 else ("active" if step == 3 else "")
        step_class4 = "completed" if step > 4 else ("active" if step == 4 else "")
        step_class5 = "completed" if step == 5 else ""
        
        line_class1 = "completed-line" if step > 1 else ""
        line_class2 = "completed-line" if step > 2 else ""
        line_class3 = "completed-line" if step > 3 else ""
        line_class4 = "completed-line" if step > 4 else ""
        
        st.markdown(f"""
        <div class="step-indicator-container">
            <div class="step-indicator-node {step_class1}">
                <div class="step-indicator-num">1</div>
                <div class="step-indicator-text">Select Route</div>
            </div>
            <div class="step-indicator-line {line_class1}"></div>
            <div class="step-indicator-node {step_class2}">
                <div class="step-indicator-num">2</div>
                <div class="step-indicator-text">Verify Profile</div>
            </div>
            <div class="step-indicator-line {line_class2}"></div>
            <div class="step-indicator-node {step_class3}">
                <div class="step-indicator-num">3</div>
                <div class="step-indicator-text">Preferences</div>
            </div>
            <div class="step-indicator-line {line_class3}"></div>
            <div class="step-indicator-node {step_class4}">
                <div class="step-indicator-num">4</div>
                <div class="step-indicator-text">Payment</div>
            </div>
            <div class="step-indicator-line {line_class4}"></div>
            <div class="step-indicator-node {step_class5}">
                <div class="step-indicator-num">5</div>
                <div class="step-indicator-text">E-Ticket</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
        
        if step == 1:
            st.markdown("### Step 1: Input Route & Choose Train")
            b_date = st.date_input("Departure Journey Date", min_value=datetime.date.today())
            
            # Check pre-selected train from other pages
            preselected_idx = 0
            
            time_filter = ""
            if b_date == datetime.date.today():
                current_time = datetime.datetime.now().strftime('%H:%M:%S')
                time_filter = f" WHERE DepartureTime > '{current_time}'"
            
            trains = run_query(f"SELECT TrainID, TrainName, TrainNumber, DepartureTime, ArrivalTime, SourceStation, DestinationStation FROM Train{time_filter}")
            
            if trains:
                train_options = {f"{t['TrainNumber']} - {t['TrainName']} (Dep: {t['DepartureTime']} | Arr: {t['ArrivalTime']})": t['TrainID'] for t in trains}
                
                # Preset selection if coming from train lookup cards
                if 'preselected_train_id' in st.session_state:
                    p_id = st.session_state['preselected_train_id']
                    for idx, (label, val) in enumerate(train_options.items()):
                        if val == p_id:
                            preselected_idx = idx
                            break
                    del st.session_state['preselected_train_id']
                
                b_train = st.selectbox("Select Train", list(train_options.keys()), index=preselected_idx)
                b_tid = train_options[b_train]
                
                selected_train = next((t for t in trains if t['TrainID'] == b_tid), None)
                if selected_train:
                    src, dst = selected_train['SourceStation'], selected_train['DestinationStation']
                    if src in STATIONS and dst in STATIONS:
                        i1, i2 = STATIONS.index(src), STATIONS.index(dst)
                        route_stations = STATIONS[i1:i2+1] if i1 <= i2 else STATIONS[i2:i1+1][::-1]
                    else:
                        route_stations = STATIONS
                else:
                    route_stations = STATIONS
                    
                b_source = st.selectbox("Boarding Station", route_stations, index=0)
                b_dest = st.selectbox("Drop-off Station", route_stations, index=len(route_stations)-1)
                
                num_passengers = st.number_input("Number of Passengers", min_value=1, max_value=6, value=1)
                
                is_chair_car = any(x in b_train for x in ['Vande Bharat', 'Shatabdi', 'Tejas'])
                coach_options = ["Chair Car", "Exec Chair Car"] if is_chair_car else ["Sleeper", "3AC", "2AC"]
                
                # Check for Tatkal
                days_until = (b_date - datetime.date.today()).days
                if days_until <= 1:
                    is_tatkal = st.checkbox("Book in Tatkal Quota (1.5x Premium)", value=st.session_state.get('tatkal_suggested', False))
                    b_coach = "Tatkal" if is_tatkal else st.selectbox("Coach Type", coach_options)
                else:
                    is_tatkal = False
                    st.info("Tatkal quota window opens 24 hours prior to departure.")
                    b_coach = st.selectbox("Coach Type", coach_options)
                
                avail_res = run_query("SELECT CheckSeatAvailability(%s, %s) as Avail", (b_tid, b_date))
                avail_seats = avail_res[0]['Avail'] if avail_res else 0
                
                st.markdown(f"""
                <div class="custom-card" style="border-left: 5px solid #1565C0;">
                    <span style="font-size:14px; font-weight:600; color:#64748B;">CURRENT CAPACITY AVAILABLE:</span>
                    <h3 style="margin:5px 0 0 0; color:#2E7D32; font-family:'Outfit';">{avail_seats} Seats Left</h3>
                </div>
                """, unsafe_allow_html=True)
                
                if avail_seats == 0 and not is_tatkal:
                    st.warning("No seats remaining in Standard Quota. Waiting list rules apply.")
                    if days_until <= 1:
                        if st.button("Query Tatkal Seat Matrix"):
                            st.session_state['tatkal_suggested'] = True
                            st.rerun()
                            
                if avail_seats > 0:
                    if avail_seats < num_passengers:
                        st.warning(f"Only {avail_seats} seats left. Cannot book {num_passengers} tickets.")
                    else:
                        if st.button("Lock Seats & Proceed", type="primary"):
                            blocked_res_ids = []
                            success = True
                            for _ in range(num_passengers):
                                out_args = call_proc('BlockSeat', (st.session_state['passenger_id'], b_tid, b_date.strftime('%Y-%m-%d'), b_source, b_dest, b_coach, 0, ''))
                                res_id = out_args[6]
                                if res_id != -1:
                                    blocked_res_ids.append(res_id)
                                else:
                                    success = False
                                    break
                            
                            if success:
                                st.session_state['booking_step'] = 2
                                st.session_state['blocked_res_ids'] = blocked_res_ids
                                st.session_state['b_tid'] = b_tid
                                st.session_state['b_source'] = b_source
                                st.session_state['b_dest'] = b_dest
                                st.session_state['b_coach'] = b_coach
                                st.session_state['b_date'] = b_date
                                st.session_state['num_passengers'] = num_passengers
                                st.rerun()
                            else:
                                st.error("Unable to secure seat lock for all passengers. Another passenger may have finalized it first.")
                else:
                    if st.button("Join Waiting List Queue"):
                        out = call_proc('BookTicket', (st.session_state['passenger_id'], b_tid, b_date.strftime('%Y-%m-%d'), b_source, b_dest, b_coach, 'No Preference', 'No Meal', 0, ''))
                        if out[8] != -1:
                            st.success("Successfully registered on the Waiting List queue!")
                            st.session_state['booking_step'] = 1
            else:
                st.info("No active trains are running matching these specifications or departure times.")
                
        elif step == 2:
            st.markdown("### Step 2: Passenger Profile Verification")
            st.info("⏱️ Seats have been secured for you. You have 300 seconds to verify passenger details.")
            
            p_info = run_query("SELECT PassengerName, Age, Gender, MobileNumber, Email, IdentityProofNumber FROM Passenger WHERE PassengerID=%s", (st.session_state['passenger_id'],))
            if p_info:
                p = p_info[0]
                st.markdown(f"""
                <div class="custom-card">
                    <div class="custom-card-header">Passenger Summary</div>
                    <table style="width:100%; font-size:14px; border-collapse: collapse;">
                        <tr><td style="padding:8px 0; color:#64748B;"><b>Name:</b></td><td>{p['PassengerName']}</td></tr>
                        <tr><td style="padding:8px 0; color:#64748B;"><b>Age / Gender:</b></td><td>{p['Age']} / {p['Gender']}</td></tr>
                        <tr><td style="padding:8px 0; color:#64748B;"><b>Mobile:</b></td><td>{p['MobileNumber']}</td></tr>
                        <tr><td style="padding:8px 0; color:#64748B;"><b>Email:</b></td><td>{p['Email']}</td></tr>
                        <tr><td style="padding:8px 0; color:#64748B;"><b>ID Proof Document:</b></td><td>{p['IdentityProofNumber']}</td></tr>
                    </table>
                </div>
                """, unsafe_allow_html=True)
            
            st.markdown(f"**Booking for {st.session_state.get('num_passengers', 1)} passenger(s).** Additional co-passengers will travel under this primary booking account.")
            
            if st.button("Verify & Proceed to Preferences", type="primary"):
                st.session_state['booking_step'] = 3
                st.rerun()
                
        elif step == 3:
            st.markdown("### Step 3: Passenger Details & Preferences")
            st.info("⏱️ Seats are locked. Enter passenger names and configure seating preference and onboard meal options.")
            
            num_passengers = st.session_state.get('num_passengers', 1)
            pref_options = ["No Preference", "Window Seat", "Non-Window Seat"] if "Chair" in st.session_state['b_coach'] else ["No Preference", "Lower", "Middle", "Upper", "Side Lower", "Side Upper"]
            
            for i in range(num_passengers):
                st.markdown(f"**Passenger {i+1}**")
                col1, col2, col3 = st.columns(3)
                with col1:
                    default_name = st.session_state.get('username', '') if i == 0 else ""
                    st.session_state[f'p_name_{i}'] = st.text_input("Name", value=default_name, key=f"name_input_{i}")
                with col2:
                    st.session_state[f'b_pref_{i}'] = st.selectbox("Berth Preference", pref_options, key=f"pref_input_{i}")
                with col3:
                    st.session_state[f'b_meal_{i}'] = st.selectbox("Meal Option", ["No Meal", "Veg", "Non-Veg"], key=f"meal_input_{i}")
            
            # Draw a visual mini seat map for confirmation
            st.markdown("#### Confirm Seat Allocation Layout")
            st.info("System will automatically assign seat based on preference.")
            
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Proceed to Fare Payment", type="primary"):
                    st.session_state['booking_step'] = 4
                    st.rerun()
            with col2:
                if st.button("Release Lock & Cancel"):
                    for res_id in st.session_state['blocked_res_ids']:
                        run_query("UPDATE Reservation SET ReservationStatus='Cancelled' WHERE ReservationID=%s", (res_id,), fetch=False)
                    st.session_state['booking_step'] = 1
                    st.session_state['blocked_res_ids'] = []
                    st.session_state['tatkal_suggested'] = False
                    st.rerun()
                    
        elif step == 4:
            st.markdown("### Step 4: Booking Summary & Payment")
            
            fare_res = run_query("SELECT CalculateFare(%s, %s, %s, %s, %s) as Fare", (st.session_state['b_tid'], st.session_state['b_source'], st.session_state['b_dest'], st.session_state['b_coach'], st.session_state.get('b_meal_0', 'No Meal')))
            base_fare = fare_res[0]['Fare'] if fare_res else 0.00
            total_fare = base_fare * st.session_state.get('num_passengers', 1)
            st.session_state['b_fare'] = total_fare
            
            st.markdown(f"""
            <div class="custom-card" style="border-left: 5px solid #2E7D32;">
                <h3 style="margin:0 0 5px 0; color:#0B1F3A; font-family:'Outfit';">Fare Summary</h3>
                <p style="margin:0; font-size:14px; color:#64748B;">Total Estimated Ticket Price ({st.session_state.get('num_passengers', 1)} tickets, inclusive of services & tax):</p>
                <h2 style="margin:5px 0 0 0; color:#2E7D32; font-family:'Outfit';">₹ {total_fare:,.2f}</h2>
            </div>
            """, unsafe_allow_html=True)
            
            st.markdown("#### Select Payment Method")
            pay_mode = st.radio("Payment Method", ["Credit/Debit Card", "UPI"])
            
            if pay_mode == "Credit/Debit Card":
                card_no = st.text_input("Card Number", placeholder="XXXX - XXXX - XXXX - XXXX")
                col1, col2 = st.columns(2)
                with col1:
                    card_expiry = st.text_input("Expiry Date", placeholder="MM/YY")
                with col2:
                    card_cvv = st.text_input("Security Code (CVV)", type="password", placeholder="***")
                pay_ready = bool(card_no and card_expiry and card_cvv)
            else:
                upi_id = st.text_input("Enter your UPI ID", placeholder="yourname@upi")
                st.info("Receiver: bharatexpress@upi")
                pay_ready = bool(upi_id)
                
            col3, col4 = st.columns(2)
            with col3:
                if st.button("Authorize Payment & Book", type="primary"):
                    if not pay_ready:
                        st.error("Please fill in required payment details.")
                    else:
                        all_success = True
                        for idx, res_id in enumerate(st.session_state['blocked_res_ids']):
                            pref = st.session_state.get(f'b_pref_{idx}', 'No Preference')
                            meal = st.session_state.get(f'b_meal_{idx}', 'No Meal')
                            out_args = call_proc('FinalizeBooking', (res_id, pref, meal, ''))
                            msg = out_args[3]
                            if msg != 'Confirmed':
                                all_success = False
                                
                        if all_success:
                            st.success("Payment authorized! Your tickets are confirmed.")
                            st.session_state['booking_step'] = 5
                            queue_announcement('booking', f'PNR number is now available. ')
                            st.rerun()
                        else:
                            st.error(f"Transaction failed or partially failed (Unlock timeout).")
                            st.session_state['booking_step'] = 1
                            st.session_state['blocked_res_ids'] = []
                            st.session_state['tatkal_suggested'] = False
                            st.rerun()
            with col4:
                if st.button("Decline & Abort"):
                    for res_id in st.session_state['blocked_res_ids']:
                        run_query("UPDATE Reservation SET ReservationStatus='Cancelled' WHERE ReservationID=%s", (res_id,), fetch=False)
                    st.session_state['booking_step'] = 1
                    st.session_state['blocked_res_ids'] = []
                    st.session_state['tatkal_suggested'] = False
                    st.rerun()
                    
        elif step == 5:
            st.markdown("### Step 5: Digital Boarding E-Tickets")
            for idx, res_id in enumerate(st.session_state['blocked_res_ids']):
                ticket_info = run_query(
                    "SELECT r.ReservationID, r.ReservationStatus, r.SeatNumber, r.JourneyDate, r.BoardingStation, r.DropOffStation, r.BerthPreference, r.MealOption, r.CoachType, t.FareAmount, tr.TrainName, tr.TrainNumber, p.PassengerName "
                    "FROM Reservation r JOIN Ticket t ON r.ReservationID = t.ReservationID "
                    "JOIN Train tr ON r.TrainID = tr.TrainID "
                    "JOIN Passenger p ON r.PassengerID = p.PassengerID "
                    "WHERE r.ReservationID=%s", (res_id,)
                )
                if ticket_info:
                    info = ticket_info[0]
                    display_name = st.session_state.get(f'p_name_{idx}', info['PassengerName'])
                    
                    # Render Ticket UI
                    st.markdown(f"""
                    <div class="ticket-wrapper" style="margin-bottom: 20px;">
                        <div class="ticket-header">
                            <div style="font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 2px; color: #FFC107;">E-Ticket / Boarding Pass</div>
                            <div class="train-name" style="color: white; font-size: 21px; margin-top: 5px; font-weight:700;">{info['TrainName']}</div>
                            <div style="font-size: 13px; opacity: 0.8;">Train #{info['TrainNumber']}</div>
                            <div class="ticket-pnr-badge">PNR: {info['TrainNumber']}{info['ReservationID']}</div>
                        </div>
                        <div class="ticket-body">
                            <div class="ticket-grid">
                                <div class="ticket-field">
                                <span class="ticket-label">Passenger Name</span>
                                <span class="ticket-value">{display_name}</span>
                            </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">Journey Date</span>
                                    <span class="ticket-value">{info['JourneyDate']}</span>
                                </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">From Station</span>
                                    <span class="ticket-value">{info['BoardingStation']}</span>
                                </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">To Station</span>
                                    <span class="ticket-value">{info['DropOffStation']}</span>
                                </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">Coach & Seat</span>
                                    <span class="ticket-value">{format_seat(info['CoachType'], info['SeatNumber'])}</span>
                                </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">Berth & Meal</span>
                                    <span class="ticket-value">{info['BerthPreference']} | {info['MealOption']}</span>
                                </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">Fare Amount</span>
                                    <span class="ticket-value" style="color: #2E7D32;">₹ {info['FareAmount']}</span>
                                </div>
                                <div class="ticket-field">
                                    <span class="ticket-label">Reservation Status</span>
                                    <span class="ticket-value" style="color: #1565C0; font-weight: 700;">{info['ReservationStatus']}</span>
                                </div>
                            </div>
                            <div class="ticket-barcode-box">
                                <div class="ticket-qr-container">
                                    <img src="https://api.qrserver.com/v1/create-qr-code/?size=110x110&data={info['TrainNumber']}{info['ReservationID']}" style="border: 4px solid white; box-shadow: 0 4px 10px rgba(0,0,0,0.1); border-radius: 8px;" />
                                </div>
                                <div style="font-size: 10px; color: #94A3B8; margin-top: 8px;">Scan Barcode for Gate Validation</div>
                            </div>
                        </div>
                    </div>
                    """, unsafe_allow_html=True)
                    
                    # Plain Text backup download button
                    ticket_text = f"""=========================================
                E-TICKET / BOARDING PASS
    =========================================
    PASSENGER: {display_name}
    TRAIN:     {info['TrainName']} ({info['TrainNumber']})
    DATE:      {info['JourneyDate']}
    FROM:      {info['BoardingStation']}
    TO:        {info['DropOffStation']}
    -----------------------------------------
    PNR NO:    {info['TrainNumber']}{info['ReservationID']}
    STATUS:    {info['ReservationStatus']}
    SEAT:      {format_seat(info['CoachType'], info['SeatNumber'])}
    PREF:      {info['BerthPreference']}
    MEAL:      {info['MealOption']}
    FARE:      ₹{info['FareAmount']}
    -----------------------------------------
                || | ||| || ||| | |||
                1234890023409823409
    ========================================="""
                    st.download_button("Download Text Ticket", ticket_text, file_name=f"ticket_{info['ReservationID']}.txt", type="primary", key=f"dl_{info['ReservationID']}")
            
            if st.button("Complete & Restart"):
                st.session_state['booking_step'] = 1
                st.session_state['blocked_res_ids'] = []
                st.session_state['tatkal_suggested'] = False
                st.rerun()

elif choice == "My Bookings":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Your Personal Bookings</h2></div>", unsafe_allow_html=True)
    
    if not st.session_state['logged_in'] or st.session_state['role'] != 'Passenger':
        st.warning("Please log in as a Passenger to view your active bookings.")
    else:
        # Show options to cancel tickets directly from here as well
        st.markdown("### Manage Active Reservations")
        
        my_res = run_query(
            "SELECT r.ReservationID, t.TrainNumber, r.TrainID, t.TrainName, r.JourneyDate, r.BoardingStation, r.DropOffStation, r.ReservationStatus, r.CoachType, r.SeatNumber "
            "FROM Reservation r JOIN Train t ON r.TrainID = t.TrainID WHERE r.PassengerID=%s AND r.ReservationStatus IN ('Confirmed', 'Waiting')",
            (st.session_state['passenger_id'],)
        )
        
        if my_res:
            for r in my_res:
                pnr = f"{r['TrainNumber']}{r['ReservationID']}"
                st.markdown(f"""
                <div class="custom-card" style="border-left: 5px solid #1565C0;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <span style="font-weight:700; color:#0B1F3A; font-size:16px;">{r['TrainName']} (#{r['TrainNumber']})</span>
                        <span class="train-number-badge" style="background:#E0F2FE; color:#0369A1;">PNR {pnr}</span>
                    </div>
                    <div style="margin-top:10px; font-size:14px; color:#475569;">
                        <b>Route:</b> {r['BoardingStation']} → {r['DropOffStation']}<br/>
                        <b>Journey Date:</b> {r['JourneyDate']}<br/>
                        <b>Status:</b> {r['ReservationStatus']} | <b>Seat:</b> {format_seat(r['CoachType'], r['SeatNumber'])}
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Cancellation action
                if st.button(f"Cancel Ticket {pnr}", key=f"cancel_btn_{r['ReservationID']}", use_container_width=True):
                    try:
                        call_proc('CancelTicket', (r['ReservationID'],))
                        st.success(f"Ticket {pnr} successfully cancelled!")
                        queue_announcement('cancellation')
                        st.rerun()
                    except Exception as e:
                        st.error(f"Cancellation error: {e}")
        else:
            st.info("You do not have any active confirmed or waiting list reservations.")

elif choice == "Search Trains":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Train Finder & Coach Mapping</h2></div>", unsafe_allow_html=True)
    
    # Combined Lookup and Fare Calculator tab
    lookup_tab, fare_tab = st.tabs(["🔍 Search Trains & View Seat Map", "💰 Fare Estimator"])
    
    with lookup_tab:
        trains = run_query("SELECT TrainID, TrainName, TrainNumber, SourceStation, DestinationStation, DepartureTime, ArrivalTime, TotalSeats FROM Train")
        if trains:
            train_options = {f"{t['TrainNumber']} - {t['TrainName']} ({t['SourceStation']} to {t['DestinationStation']})": t['TrainID'] for t in trains}
            selected_train = st.selectbox("Choose Train to Inspect Map", list(train_options.keys()))
            t_id = train_options[selected_train]
            j_date = st.date_input("Journey Date", min_value=datetime.date.today(), key="search_j_date")
            
            t_data = next(item for item in trains if item["TrainID"] == t_id)
            total_seats = t_data['TotalSeats']
            is_chair_car = any(x in t_data['TrainName'] for x in ['Vande Bharat', 'Shatabdi', 'Tejas'])
            seats_per_coach = 70 if is_chair_car else 72
            
            if st.button("Generate Seating Grid", type="primary"):
                st.session_state['selected_train_for_map'] = t_id
                st.session_state['selected_date_for_map'] = j_date
                st.session_state['show_seat_map'] = True
                st.session_state['viewing_coach'] = None
                
            if st.session_state.get('show_seat_map') and st.session_state.get('selected_train_for_map') == t_id:
                res_data = run_query("SELECT SeatNumber, ReservationStatus FROM Reservation WHERE TrainID=%s AND JourneyDate=%s", (t_id, j_date))
                confirmed_seats = [r['SeatNumber'] for r in res_data if r['ReservationStatus'] == 'Confirmed']
                waiting_count = len([r for r in res_data if r['ReservationStatus'] == 'Waiting'])
                avail = max(0, total_seats - len(confirmed_seats))
                
                st.markdown(f"""
                <div class="metrics-grid" style="margin-top:20px;">
                    <div class="dashboard-metric-card" style="padding:12px 18px;">
                        <span class="metric-title" style="font-size:10px;">Capacity</span>
                        <h4 style="margin:2px 0; font-family:'Outfit';">{total_seats} Seats</h4>
                    </div>
                    <div class="dashboard-metric-card" style="padding:12px 18px;">
                        <span class="metric-title" style="font-size:10px;">Booked</span>
                        <h4 style="margin:2px 0; color:#EF4444; font-family:'Outfit';">{len(confirmed_seats)} Seats</h4>
                    </div>
                    <div class="dashboard-metric-card" style="padding:12px 18px;">
                        <span class="metric-title" style="font-size:10px;">Waiting Queue</span>
                        <h4 style="margin:2px 0; color:#FF9800; font-family:'Outfit';">{waiting_count} List</h4>
                    </div>
                    <div class="dashboard-metric-card" style="padding:12px 18px;">
                        <span class="metric-title" style="font-size:10px;">Available</span>
                        <h4 style="margin:2px 0; color:#2E7D32; font-family:'Outfit';">{avail} Seats</h4>
                    </div>
                </div>
                """, unsafe_allow_html=True)
                
                # Render visual coach elements
                st.markdown("### Choose Coach Compartment")
                num_coaches = total_seats // seats_per_coach
                
                cols = st.columns(min(num_coaches, 10))
                for i in range(num_coaches):
                    col = cols[i % 10]
                    if is_chair_car:
                        coach_name = f"C{i+1}"
                    else:
                        if i < 10: coach_name = f"S{i+1}"
                        elif i < 15: coach_name = f"B{i-9}"
                        else: coach_name = f"A{i-14}"
                        
                    if col.button(coach_name, key=f"coach_btn_{i}"):
                        st.session_state['viewing_coach'] = coach_name
                        st.session_state['viewing_coach_idx'] = i
                        
                if st.session_state.get('viewing_coach'):
                    coach_idx = st.session_state.get('viewing_coach_idx', 0)
                    base_seat = coach_idx * seats_per_coach
                    st.markdown(f"#### Coach Allocation Map: **{st.session_state['viewing_coach']}**")
                    
                    # Custom seat map renderer helper
                    def draw_seat_node(seat_num, label):
                        rel_seat_num = ((seat_num - 1) % seats_per_coach) + 1
                        if seat_num in confirmed_seats:
                            st.markdown(f"""
                            <div class="seat-node seat-booked">
                                <span>{rel_seat_num}</span>
                                <span style="font-size:8px; opacity:0.8;">{label}</span>
                            </div>
                            """, unsafe_allow_html=True)
                        else:
                            btn_lbl = f"✓ {rel_seat_num} {label}" if st.session_state['selected_seat'] == seat_num else f"{rel_seat_num} {label}"
                            if st.button(btn_lbl, key=f"seat_{seat_num}", use_container_width=True):
                                if st.session_state['selected_seat'] == seat_num:
                                    st.session_state['selected_seat'] = None
                                else:
                                    st.session_state['selected_seat'] = seat_num
                                st.rerun()
                                
                    if is_chair_car:
                        st.info("Layout Structure (3x2): Window (W) | Middle (M) | Aisle (A)")
                        for row in range(14):
                            start = base_seat + (row * 5)
                            st.markdown(f"**Row {row+1}**")
                            c1, c2, c3, c_gap, c4, c5 = st.columns([1, 1, 1, 0.4, 1, 1])
                            with c1: draw_seat_node(start+1, "W")
                            with c2: draw_seat_node(start+2, "M")
                            with c3: draw_seat_node(start+3, "A")
                            with c_gap: st.write("")
                            with c4: draw_seat_node(start+4, "A")
                            with c5: draw_seat_node(start+5, "W")
                            st.divider()
                    else:
                        st.info("Sleeper Layout Compartments (LB=Lower, MB=Middle, UB=Upper, SL=Side Lower, SU=Side Upper)")
                        for comp in range(9):
                            start = base_seat + (comp * 8)
                            st.markdown(f"**Compartment {comp+1}**")
                            c1, c2, c_gap, c3 = st.columns([1.2, 1.2, 0.4, 1.2])
                            with c1:
                                draw_seat_node(start+1, "LB")
                                draw_seat_node(start+2, "MB")
                                draw_seat_node(start+3, "UB")
                            with c2:
                                draw_seat_node(start+4, "LB")
                                draw_seat_node(start+5, "MB")
                                draw_seat_node(start+6, "UB")
                            with c_gap:
                                st.write("")
                            with c3:
                                draw_seat_node(start+7, "SL")
                                draw_seat_node(start+8, "SU")
                            st.divider()
                            
                    # Show selected seat message
                    if st.session_state['selected_seat']:
                        st.success(f"You have selected Seat: **{st.session_state['selected_seat']}**")
                        if st.session_state['role'] == 'Passenger':
                            if st.button("Proceed to Booking with this Seat", type="primary"):
                                st.session_state['active_tab'] = "Book Ticket"
                                st.session_state['booking_step'] = 1
                                st.rerun()
                                
                    if waiting_count > 0:
                        st.warning(f"Waiting List queue currently contains {waiting_count} requests.")
        else:
            st.info("No trains available in the fleet.")
            
    with fare_tab:
        st.markdown("### Estimate Fare Amount")
        trains = run_query("SELECT TrainID, TrainName, TrainNumber, SourceStation, DestinationStation FROM Train")
        if trains:
            tr_opts = {t['TrainName']: t['TrainID'] for t in trains}
            f_train = st.selectbox("Select Train Route", list(tr_opts.keys()))
            t_id = tr_opts[f_train]
            
            selected_train = next((t for t in trains if t['TrainID'] == t_id), None)
            if selected_train:
                src, dst = selected_train['SourceStation'], selected_train['DestinationStation']
                if src in STATIONS and dst in STATIONS:
                    i1, i2 = STATIONS.index(src), STATIONS.index(dst)
                    route_stations = STATIONS[i1:i2+1] if i1 <= i2 else STATIONS[i2:i1+1][::-1]
                else:
                    route_stations = STATIONS
            else:
                route_stations = STATIONS
                
            f_source = st.selectbox("Origin Boarding Station", route_stations, index=0)
            f_dest = st.selectbox("Target Drop-off Station", route_stations, index=len(route_stations)-1)
            is_chair = any(x in f_train for x in ['Vande Bharat', 'Shatabdi', 'Tejas'])
            coach_options = ["Chair Car", "Exec Chair Car", "Tatkal"] if is_chair else ["Sleeper", "3AC", "2AC", "Tatkal"]
            f_coach = st.selectbox("Coach Category", coach_options)
            
            if st.button("Estimate Fare Price", type="primary"):
                res = run_query("SELECT CalculateFare(%s, %s, %s, %s, 'No Meal') as Fare", (tr_opts[f_train], f_source, f_dest, f_coach))
                if res:
                    st.success(f"Calculated Estimated Fare: ₹ {res[0]['Fare']:,.2f}")
        else:
            st.info("No trains registered.")

elif choice == "Analytics":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Real-Time Operations Analytics</h2></div>", unsafe_allow_html=True)
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.markdown("### Most Popular Train Routes")
        pop_routes = run_query(
            "SELECT t.TrainName, COUNT(r.ReservationID) as Bookings "
            "FROM Train t LEFT JOIN Reservation r ON t.TrainID = r.TrainID "
            "GROUP BY t.TrainID ORDER BY Bookings DESC"
        )
        if pop_routes:
            df_routes = pd.DataFrame(pop_routes)
            # Plotly Donut Chart
            fig1 = px.pie(df_routes, names="TrainName", values="Bookings", hole=0.45,
                          color_discrete_sequence=px.colors.qualitative.G10)
            fig1.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Inter, sans-serif", size=12),
                margin=dict(t=10, b=10, l=10, r=10)
            )
            st.plotly_chart(fig1, use_container_width=True)
            
    with col2:
        st.markdown("### Daily Revenue Collection")
        revenue = run_query(
            "SELECT tk.BookingDate, SUM(tk.FareAmount) as Revenue "
            "FROM Ticket tk JOIN Reservation r ON tk.ReservationID = r.ReservationID "
            "WHERE tk.PaymentStatus='Paid' AND r.ReservationStatus='Confirmed' "
            "GROUP BY tk.BookingDate ORDER BY tk.BookingDate"
        )
        if revenue:
            df_rev = pd.DataFrame(revenue)
            df_rev['Revenue'] = df_rev['Revenue'].astype(float)
            df_rev['BookingDate'] = pd.to_datetime(df_rev['BookingDate'])
            # Plotly Area Chart
            fig2 = px.area(df_rev, x="BookingDate", y="Revenue", labels={"BookingDate": "Booking Date", "Revenue": "Revenue (₹)"})
            fig2.update_traces(line_color="#1565C0", fillcolor="rgba(21, 101, 192, 0.15)")
            fig2.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(family="Inter, sans-serif", size=12),
                xaxis=dict(showgrid=True, gridcolor="#F1F5F9"),
                yaxis=dict(showgrid=True, gridcolor="#F1F5F9"),
                margin=dict(t=10, b=10, l=10, r=10)
            )
            st.plotly_chart(fig2, use_container_width=True)
            
    # Draw additional analytics: Train Occupancy comparisons
    st.markdown("### Seating Occupancy Analysis by Train Fleet")
    train_seats = run_query("SELECT TrainID, TrainName, TotalSeats FROM Train")
    occupancy_data = []
    if train_seats:
        for t in train_seats:
            booked = run_query("SELECT COUNT(*) as C FROM Reservation WHERE TrainID=%s AND ReservationStatus='Confirmed'", (t['TrainID'],))
            c = booked[0]['C'] if booked else 0
            occupancy_data.append({
                "TrainName": t['TrainName'],
                "Occupied": c,
                "Available": max(0, t['TotalSeats'] - c)
            })
        df_occ = pd.DataFrame(occupancy_data)
        # Plotly Stacked Bar Chart
        fig3 = px.bar(df_occ, x="TrainName", y=["Occupied", "Available"],
                      labels={"value": "Total Seating", "variable": "Seat Status"},
                      color_discrete_map={"Occupied": "#0B1F3A", "Available": "#2E7D32"})
        fig3.update_layout(
            barmode="stack",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter, sans-serif", size=12),
            xaxis=dict(showgrid=False),
            yaxis=dict(showgrid=True, gridcolor="#F1F5F9"),
            margin=dict(t=10, b=10, l=10, r=10)
        )
        st.plotly_chart(fig3, use_container_width=True)
        
    if st.button("Force Synchronize Data", type="primary"):
        st.rerun()

elif choice == "Profile":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Your Security Profile</h2></div>", unsafe_allow_html=True)
    
    st.markdown("### Profile Verification Metadata")
    st.write(f"**Username:** {st.session_state['username']}")
    st.write(f"**Authentication Role:** {st.session_state['role']}")
    
    if st.session_state['role'] == 'Passenger':
        p_info = run_query("SELECT PassengerName, Age, Gender, MobileNumber, Email, IdentityProofNumber FROM Passenger WHERE PassengerID=%s", (st.session_state['passenger_id'],))
        if p_info:
            p = p_info[0]
            st.markdown(f"""
            <div class="custom-card" style="margin-top:20px;">
                <table style="width:100%; font-size:14px; border-collapse: collapse;">
                    <tr><td style="padding:10px 0; color:#64748B;"><b>Full Name:</b></td><td>{p['PassengerName']}</td></tr>
                    <tr><td style="padding:10px 0; color:#64748B;"><b>Age / Gender:</b></td><td>{p['Age']} / {p['Gender']}</td></tr>
                    <tr><td style="padding:10px 0; color:#64748B;"><b>Contact Mobile:</b></td><td>{p['MobileNumber']}</td></tr>
                    <tr><td style="padding:10px 0; color:#64748B;"><b>Verified Email:</b></td><td>{p['Email']}</td></tr>
                    <tr><td style="padding:10px 0; color:#64748B;"><b>Government ID Document:</b></td><td>{p['IdentityProofNumber']}</td></tr>
                </table>
            </div>
            """, unsafe_allow_html=True)

elif choice == "Settings":
    st.markdown("<div class='custom-card'><h2 style='margin-top:0; color:#0B1F3A; font-family:\"Outfit\"'>Platform Configurations</h2></div>", unsafe_allow_html=True)
    st.markdown("### System Settings")
    st.info("System configuration options and preferences are currently locked at default settings.")
    theme = st.selectbox("Preferred Styling Mode Theme", ["Light (Bharat Default)", "Dark (Developer Mode)", "System default"])
    notifications = st.checkbox("Enable Real-time SMS and Email Ticket Alerts", value=True)
    
    st.markdown("---")
    st.markdown("### Railway Announcement Audio")
    st.session_state['audio_muted'] = st.checkbox("Mute all announcements", value=st.session_state.get('audio_muted', False))
    st.session_state['audio_volume'] = st.slider("Announcement Volume", min_value=0, max_value=100, value=st.session_state.get('audio_volume', 70), format="%d%%")
    if not st.session_state['audio_muted']:
        st.caption(f"Volume set to {st.session_state['audio_volume']}%. Announcements play a railway chime followed by a spoken message.")
    else:
        st.caption("All announcements are currently muted.")
    
    st.write("Settings auto-saved successfully.")
