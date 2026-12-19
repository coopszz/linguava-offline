import asyncio
from datetime import datetime
import os
import csv
import io
import sqlite3
import subprocess
import tempfile
import urllib.request
import uuid
import edge_tts
import ollama
import streamlit as st
from faster_whisper import WhisperModel

st.set_page_config(
    page_title="LINGUAVA — Voice Heritage & AI Assistant",
    page_icon="🎙️",
    layout="centered",
)

# ---------------------------------------------------------------------------
# VoiceSeed Local SQLite Setup (100% Offline)
# ---------------------------------------------------------------------------

# Hide Streamlit Deploy button, top header bar, and footer for a clean hackathon demo
st.markdown("""
<style>
header[data-testid="stHeader"],
div[data-testid="stToolbar"],
div[data-testid="stDecoration"],
#MainMenu,
footer {
    display: none !important;
    visibility: hidden !important;
    height: 0 !important;
}
.block-container {
    padding-top: 1.5rem !important;
}
</style>
""", unsafe_allow_html=True)

DB_PATH = "voiceseed.db"
AUDIO_DIR = "voiceseed_audio"
os.makedirs(AUDIO_DIR, exist_ok=True)

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS entries (
            id TEXT PRIMARY KEY,
            language TEXT NOT NULL,
            concept_label TEXT NOT NULL,
            meaning_en_ta TEXT NOT NULL,
            speaker_variant TEXT,
            consent_ok INTEGER DEFAULT 1,
            status TEXT DEFAULT 'Pending Review',
            audio_path TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()

init_db()

VOICESEED_NODES = [
    "Badaga (Nilgiris)",
    "Toda (Nilgiris)",
    "Kota (Nilgiris)",
    "Irula (TN / Kerala)",
    "Kurumba (Nilgiris)",
    "Soliga / Solaga (TN / KA)",
    "Paniya (TN / Kerala)",
    "Urali (TN / Kerala)",
    "Kathodi (TN / Borders)",
    "Maliyad (TN)",
    "Chetti Bhasha (TN)",
]

LANGUAGES = {
    "English": {
        "code": "en",
        "short": "English",
        "whisper": "en",
        "espeak": "en",
        "edge_voice": "en-IN-NeerjaNeural",
        "prompt": "You are LINGUAVA. Reply politely and simply in 2 short sentences in English.",
        "sample": "What documents are needed for a farmer welfare scheme?",
        "cached_reply": "For most farmer welfare schemes, you need your ID card, land ownership record, and bank passbook details. You can apply easily at your nearest agriculture or e-service center.",
    },
    "தமிழ் (Tamil)": {
        "code": "ta",
        "short": "தமிழ்",
        "whisper": "ta",
        "espeak": "ta",
        "edge_voice": "ta-IN-PallaviNeural",
        "prompt": "நீங்கள் LINGUAVA. மரியாதையாகவும் எளிமையாகவும் 2 குறுகிய வாக்கியங்களில் தமிழில் பதிலளிக்கவும்.",
        "sample": "பிஎம் கிசான் திட்டத்திற்கு என்ன ஆவணங்கள் தேவை?",
        "cached_reply": "பிஎம் கிசான் திட்டத்திற்கு ஆதார் அட்டை, நிலப் பட்டா மற்றும் வங்கி கணக்கு விவரங்கள் தேவை. அருகிலுள்ள இ-சேவை மையத்தில் எளிதாக விண்ணப்பிக்கலாம்.",
    },
    "படுகா (Baduga)": {
        "code": "bfq",
        "short": "படுகா",
        "whisper": "ta",
        "espeak": "ta",
        "edge_voice": "ta-IN-PallaviNeural",
        "prompt": "நீங்கள் LINGUAVA. நீலகிரி விவசாயிகளுக்கு எளிமையாகவும் 2 குறுகிய வாக்கியங்களில் பதிலளிக்கவும்.",
        "sample": "நீலகிரி தேயிலை விவசாயிகளுக்கு அரசு மானியம் எப்படி கிடைக்கும்?",
        "cached_reply": "நீலகிரி தேயிலை மற்றும் காய்கறி விவசாயிகளுக்கு ஆதார் அட்டை மற்றும் நிலப் பட்டா இருந்தால் தோட்டக்கலைத் துறை மூலம் உர மானியம் கிடைக்கும். அருகிலுள்ள வேளாண்மை அலுவலகத்தில் விண்ணப்பிக்கலாம்.",
    },
    "हिन्दी (Hindi)": {
        "code": "hi",
        "short": "हिन्दी",
        "whisper": "hi",
        "espeak": "hi",
        "edge_voice": "hi-IN-SwaraNeural",
        "prompt": "आप LINGUAVA हैं। सरल और सम्मानजनक हिंदी में 2 छोटे वाक्यों में उत्तर दें।",
        "sample": "आयुष्मान भारत कार्ड के लिए कौन से दस्तावेज़ चाहिए?",
        "cached_reply": "आयुष्मान भारत कार्ड के लिए आपका आधार कार्ड और राशन कार्ड ज़रूरी है। आप नज़दीकी कॉमन सर्विस सेंटर में जाकर इसे मुफ़्त बनवा सकते हैं।",
    },
    "తెలుగు (Telugu)": {
        "code": "te",
        "short": "తెలుగు",
        "whisper": "te",
        "espeak": "te",
        "edge_voice": "te-IN-ShrutiNeural",
        "prompt": "మీరు LINGUAVA. సులభమైన తెలుగులో 2 చిన్న వాక్యాలలో సమాధానం ఇవ్వండి.",
        "sample": "వరి సాగుకు ప్రభుత్వ రాయితీ ఎలా పొందాలి?",
        "cached_reply": "వరి సాగు రాయితీ కోసం ఆధార్ కార్డు, పట్టాదార్ పాస్‌బుక్ మరియు బ్యాంక్ వివరాలు అవసరం. మీ సమీపంలోని రైతు భరోసా కేంద్రంలో దరఖాస్తు చేసుకోవచ్చు.",
    },
    "ಕನ್ನಡ (Kannada)": {
        "code": "kn",
        "short": "ಕನ್ನಡ",
        "whisper": "kn",
        "espeak": "kn",
        "edge_voice": "kn-IN-SapnaNeural",
        "prompt": "ನೀವು LINGUAVA. ಸರಳ ಕನ್ನಡದಲ್ಲಿ 2 ಸಣ್ಣ ವಾಕ್ಯಗಳಲ್ಲಿ ಉತ್ತರಿಸಿ.",
        "sample": "ಬೆಳೆ ವಿಮೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸುವುದು ಹೇಗೆ?",
        "cached_reply": "ಬೆಳೆ ವಿಮೆಗೆ ಅರ್ಜಿ ಸಲ್ಲಿಸಲು ಆಧಾರ್ ಕಾರ್ಡ್, ಪಹಣಿ ಪತ್ರ ಮತ್ತು ಬ್ಯಾಂಕ್ ಖಾತೆ ವಿವರಗಳು ಬೇಕಾಗುತ್ತವೆ. ಹತ್ತಿರದ ರೈತ ಸಂಪರ್ಕ ಕೇಂದ್ರದಲ್ಲಿ ನೋಂದಾಯಿಸಿಕೊಳ್ಳಿ.",
    },
}

@st.cache_resource
def load_whisper():
    return WhisperModel("tiny", device="cpu", compute_type="int8")

@st.cache_data(ttl=600)
def get_live_weather():
    try:
        req = urllib.request.Request(
            "https://wttr.in/?format=%C+%t",
            headers={"User-Agent": "curl/7.68.0"},
        )
        with urllib.request.urlopen(req, timeout=2.5) as resp:
            text = resp.read().decode("utf-8").strip()
            if text and "<html" not in text.lower():
                return text, True
    except Exception:
        pass
    return "Offline (local sensors ready)", False

def get_jarvis_briefing():
    now = datetime.now()
    hour = now.hour
    salutation = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")
    time_str = now.strftime("%I:%M %p").lstrip("0")
    date_str = now.strftime("%A, %B %d")
    weather, is_online = get_live_weather()

    if is_online:
        msg = (
            f"{salutation}. It is currently {time_str} on {date_str}. "
            f"Local weather is {weather}. All LINGUAVA systems are online. How can I help you?"
        )
    else:
        msg = (
            f"{salutation}. It is currently {time_str} on {date_str}. "
            f"Running in offline mode with local AI core ready. How can I help you?"
        )
    return msg, time_str, date_str, weather, is_online

def synthesize_natural_voice(text: str, edge_voice: str, espeak_voice: str, slow: bool = True) -> str:
    rate = "-15%" if slow else "+0%"
    try:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".mp3")
        tmp.close()
        async def _run():
            comm = edge_tts.Communicate(text, edge_voice, rate=rate)
            await comm.save(tmp.name)
        asyncio.run(_run())
        return tmp.name
    except Exception:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".wav")
        tmp.close()
        speed = "125" if slow else "150"
        subprocess.run(
            ["espeak-ng", "-v", espeak_voice, "-s", speed, "-w", tmp.name, text],
            check=True,
        )
        return tmp.name

# Session defaults
if "lang" not in st.session_state:
    st.session_state.lang = "English"
if "text_lang" not in st.session_state:
    st.session_state.text_lang = st.session_state.lang
if "query" not in st.session_state:
    st.session_state.query = ""
if "last_reply" not in st.session_state:
    st.session_state.last_reply = ""
if "last_audio" not in st.session_state:
    st.session_state.last_audio = None
if "history" not in st.session_state:
    st.session_state.history = []

# ---------------------------------------------------------------------------
# Top App Navigation
# ---------------------------------------------------------------------------
section = st.radio(
    "Workspace",
    ["🎙️ Voice Assistant", "🌱 VoiceSeed Archive"],
    horizontal=True,
    label_visibility="collapsed",
)

# ===========================================================================
# TAB 1: VOICE ASSISTANT (Modern + Simple)
# ===========================================================================
if section == "🎙️ Voice Assistant":
    ui_mode = st.radio(
        "Interface Mode",
        ["Modern", "Simple"],
        horizontal=True,
        label_visibility="collapsed",
    )
    is_modern = ui_mode == "Modern"
    current = LANGUAGES[st.session_state.lang]

    if is_modern:
        briefing_msg, time_str, date_str, weather_str, is_online = get_jarvis_briefing()
        net_badge = "ONLINE" if is_online else "OFFLINE"

        st.markdown("""
        <style>
        
        .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3,
        .stApp span, .stApp div[data-testid="stMarkdownContainer"],
        div[data-testid="stRadio"] label, div[data-testid="stRadio"] span,
        div[data-testid="stTextInput"] label, div[data-testid="stAudioInput"] label {
            color: #f8fafc !important;
        }
        div[data-testid="stTextInput"] input {
            background-color: rgba(255, 255, 255, 0.08) !important;
            color: #f8fafc !important;
            border: 1px solid rgba(255, 255, 255, 0.22) !important;
            border-radius: 999px !important;
            padding: 10px 18px !important;
        }
        div[data-testid="stTextInput"] input::placeholder {
            color: #94a3b8 !important;
        }
        div[data-testid="stAudioInput"] {
            background: rgba(255, 255, 255, 0.05) !important;
            border: 1px solid rgba(255, 255, 255, 0.16) !important;
            border-radius: 18px !important;
            padding: 6px !important;
        }

        .stApp {
            background: radial-gradient(circle at 50% 15%, #161038 0%, #070913 55%, #030408 100%);
            color: #f8fafc;
        }
        .hud-bar {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-family: monospace;
            font-size: 12px;
            color: #67e8f9;
            background: rgba(15, 23, 42, 0.72);
            border: 1px solid rgba(56, 189, 248, 0.28);
            border-radius: 999px;
            padding: 7px 18px;
            margin-bottom: 12px;
        }
        
        /* Fix Streamlit top header & Deploy button visibility in Modern mode */
        header[data-testid="stHeader"] {
            background: rgba(7, 9, 19, 0.85) !important;
            backdrop-filter: blur(12px) !important;
            border-bottom: 1px solid rgba(56, 189, 248, 0.15) !important;
        }
        header[data-testid="stHeader"] *,
        header[data-testid="stHeader"] button,
        [data-testid="stToolbar"] * {
            color: #e2e8f0 !important;
        }
        /* Animated Siri-style voice wave bars */
        .voice-wave {
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 6px;
            height: 36px;
            margin: 10px 0 6px 0;
        }
        .voice-wave span {
            display: block;
            width: 5px;
            border-radius: 999px;
            background: linear-gradient(180deg, #00f2fe, #a855f7, #ec4899);
            box-shadow: 0 0 10px rgba(56, 189, 248, 0.65);
            animation: waveBounce 1.2s ease-in-out infinite;
        }
        .voice-wave span:nth-child(1) { height: 10px; animation-delay: 0.0s; }
        .voice-wave span:nth-child(2) { height: 22px; animation-delay: 0.12s; }
        .voice-wave span:nth-child(3) { height: 34px; animation-delay: 0.24s; }
        .voice-wave span:nth-child(4) { height: 18px; animation-delay: 0.36s; }
        .voice-wave span:nth-child(5) { height: 30px; animation-delay: 0.48s; }
        .voice-wave span:nth-child(6) { height: 20px; animation-delay: 0.60s; }
        .voice-wave span:nth-child(7) { height: 12px; animation-delay: 0.72s; }
        @keyframes waveBounce {
            0%, 100% { transform: scaleY(0.45); opacity: 0.75; }
            50% { transform: scaleY(1.15); opacity: 1; }
        }

        .siri-orb-wrap {
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            margin: 10px 0 8px 0;
        }
        .siri-orb {
            width: 112px;
            height: 112px;
            border-radius: 50%;
            background: conic-gradient(from 0deg, #00f2fe, #4facfe, #a855f7, #ec4899, #00f2fe);
            box-shadow: 0 0 42px rgba(79, 172, 254, 0.55), 0 0 85px rgba(168, 85, 247, 0.45);
            animation: siriSpin 5s linear infinite, siriPulse 2.8s ease-in-out infinite;
        }
        @keyframes siriSpin {
            0% { transform: rotate(0deg) scale(1); }
            100% { transform: rotate(360deg) scale(1); }
        }
        @keyframes siriPulse {
            0%, 100% { filter: brightness(1); box-shadow: 0 0 38px rgba(79, 172, 254, 0.55), 0 0 75px rgba(168, 85, 247, 0.45); }
            50% { filter: brightness(1.25); box-shadow: 0 0 58px rgba(0, 242, 254, 0.75), 0 0 105px rgba(236, 72, 153, 0.55); }
        }
        .siri-title {
            font-size: 28px;
            font-weight: 700;
            letter-spacing: 2px;
            margin-top: 12px;
            background: linear-gradient(90deg, #67e8f9, #c084fc, #f472b6);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .jarvis-brief {
            background: rgba(14, 165, 233, 0.1);
            border: 1px solid rgba(56, 189, 248, 0.32);
            border-radius: 18px;
            padding: 14px 20px;
            margin: 10px 0 16px 0;
            font-size: 16px;
            line-height: 1.5;
            color: #e0f2fe;
            text-align: center;
        }
        .siri-card {
            background: rgba(255, 255, 255, 0.07);
            border: 1px solid rgba(255, 255, 255, 0.16);
            backdrop-filter: blur(18px);
            border-radius: 22px;
            padding: 20px 24px;
            margin-top: 14px;
            font-size: 19px;
            line-height: 1.6;
            color: #f8fafc;
            box-shadow: 0 12px 35px rgba(0, 0, 0, 0.35);
        }
        .stButton > button {
            border-radius: 999px !important;
            background: rgba(255, 255, 255, 0.08) !important;
            border: 1px solid rgba(255, 255, 255, 0.2) !important;
            color: #f8fafc !important;
            font-weight: 600 !important;
            height: 44px !important;
            transition: all 0.2s ease !important;
        }
        .stButton > button:hover {
            background: rgba(56, 189, 248, 0.25) !important;
            border-color: #38bdf8 !important;
        }
        div[data-testid="stRadio"] > div {
            justify-content: center;
        }
        </style>
        """, unsafe_allow_html=True)

        st.markdown(f"""
        <div class="hud-bar">
            <span>● CORE: linguava-ai</span>
            <span>🕒 {time_str}</span>
            <span>☁️ {weather_str}</span>
            <span>NET: {net_badge}</span>
        </div>
        <div class="siri-orb-wrap">
            <div class="siri-orb"></div>
            <div class="siri-title">LINGUAVA</div>
        <div class="voice-wave">
            <span></span><span></span><span></span><span></span><span></span><span></span><span></span>
        </div>
        </div>
        <div class="jarvis-brief">{briefing_msg}</div>
        """, unsafe_allow_html=True)

        lang_items = list(LANGUAGES.items())
        for row_start in (0, 3):
            lcols = st.columns(3)
            for i, (lang_name, meta) in enumerate(lang_items[row_start:row_start + 3]):
                with lcols[i]:
                    label = f"● {meta['short']}" if lang_name == st.session_state.lang else meta["short"]
                    if st.button(label, use_container_width=True, key=f"m_lang_{row_start + i}"):
                        st.session_state.lang = lang_name
                        st.session_state.text_lang = lang_name
                        st.session_state.history = []
                        st.session_state.last_reply = ""
                        st.session_state.last_audio = None
                        st.rerun()

        audio_data = st.audio_input("Speak in " + current["short"], label_visibility="collapsed")
        if audio_data is not None:
            with st.spinner("Listening offline..."):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
                    f.write(audio_data.getvalue())
                    wav_path = f.name
                segments, _ = load_whisper().transcribe(wav_path, language=current["whisper"])
                transcribed = " ".join(s.text.strip() for s in segments).strip()
                os.remove(wav_path)
                if transcribed:
                    st.session_state.query = transcribed

        def _submit_on_enter():
            st.session_state._enter_submit = True

        user_query = st.text_input(
            "Ask anything",
            value=st.session_state.query,
            placeholder=f"Ask in {current['short']} or press Enter...",
            label_visibility="collapsed",
            key="modern_query_input",
            on_change=_submit_on_enter,
        )

        c1, c2, c3 = st.columns([1, 1, 1])
        with c1:
            ask_clicked = st.button("✨ Ask LINGUAVA", use_container_width=True)
        with c2:
            demo_clicked = st.button("⚡ Instant Demo", use_container_width=True)
        with c3:
            brief_clicked = st.button("🎙️ Play Briefing", use_container_width=True)

        if brief_clicked:
            st.session_state.last_reply = briefing_msg
            cached_brief = "cache/briefing.mp3"
            if os.path.exists(cached_brief):
                st.session_state.last_audio = cached_brief
            else:
                st.session_state.last_audio = synthesize_natural_voice(
                    briefing_msg, "en-IN-NeerjaNeural", "en", False
                )
            st.rerun()

        if demo_clicked:
            st.session_state.query = current["sample"]
            mp3_path = f"cache/{current['code']}.mp3"
            st.session_state.last_reply = current["cached_reply"]
            st.session_state.last_audio = (
                mp3_path if os.path.exists(mp3_path)
                else synthesize_natural_voice(current["cached_reply"], current["edge_voice"], current["espeak"], False)
            )
            st.rerun()

        if "text_target" not in locals():
            text_target = current
        _enter_pressed = st.session_state.pop("_enter_submit", False)
        if (ask_clicked or _enter_pressed) and user_query.strip():
            if user_query.strip() == current["sample"] and os.path.exists(f"cache/{current['code']}.mp3"):
                st.session_state.last_reply = current["cached_reply"]
                st.session_state.last_audio = f"cache/{current['code']}.mp3"
            else:
                with st.spinner("Processing..."):
                    recent_history = st.session_state.history[-4:]
                    forced_prompt = f"{user_query}\n\nIMPORTANT: Reply ONLY in {st.session_state.text_lang}. Do NOT use English words or English sentences."
                    messages = [{"role": "system", "content": (locals().get("text_target") or current)["prompt"]}] + recent_history + [{"role": "user", "content": forced_prompt}]
                    try:
                        res = ollama.chat(model="linguava-ai", messages=messages)
                        reply = res["message"]["content"]
                        st.session_state.history.append({"role": "user", "content": user_query})
                        st.session_state.history.append({"role": "assistant", "content": reply})
                    except Exception:
                        reply = current["cached_reply"]
                    st.session_state.last_reply = reply
                    st.session_state.last_audio = synthesize_natural_voice(
                        reply, text_target["edge_voice"], text_target["espeak"], False
                    )
            st.rerun()

        if st.session_state.last_reply:
            st.markdown(f'<div class="siri-card">{st.session_state.last_reply}</div>', unsafe_allow_html=True)
            if st.session_state.last_audio and os.path.exists(st.session_state.last_audio):
                fmt = "audio/mp3" if st.session_state.last_audio.endswith(".mp3") else "audio/wav"
                st.audio(st.session_state.last_audio, format=fmt, autoplay=True)
            if st.button("🗑️ Clear Chat", key="clear_modern"):
                st.session_state.history = []
                st.session_state.query = ""
                st.session_state.last_reply = ""
                st.session_state.last_audio = None
                st.rerun()

    else:
        st.markdown("""
        <style>
        
        .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3,
        .stApp span, .stApp div[data-testid="stMarkdownContainer"],
        div[data-testid="stRadio"] label, div[data-testid="stRadio"] span,
        div[data-testid="stSelectbox"] label, div[data-testid="stTextInput"] label,
        div[data-testid="stCheckbox"] label, div[data-testid="stAudioInput"] label {
            color: #0f172a !important;
        }
        div[data-testid="stTextInput"] input,
        div[data-testid="stSelectbox"] > div > div {
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1.5px solid #cbd5e1 !important;
        }
        .simple-banner, .simple-banner * {
            color: #ffffff !important;
        }
        .simple-step {
            color: #1e3a8a !important;
        }
        .vs-banner, .vs-banner * {
            color: #ffffff !important;
        }

        .stApp {
            background-color: #f1f5f9;
            color: #0f172a;
        }
        .simple-banner {
            background: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%);
            color: #ffffff;
            padding: 22px 26px;
            border-radius: 20px;
            box-shadow: 0 10px 25px rgba(30, 58, 138, 0.2);
            margin-bottom: 18px;
        }
        .simple-step {
            display: inline-block;
            background: #dbeafe;
            color: #1e3a8a;
            font-size: 15px;
            font-weight: 800;
            padding: 6px 14px;
            border-radius: 999px;
            margin-top: 16px;
            margin-bottom: 8px;
            letter-spacing: 0.3px;
        }
        .simple-reply {
            background: #ecfdf5;
            border: 2px solid #10b981;
            border-left: 8px solid #059669;
            border-radius: 16px;
            padding: 20px 22px;
            font-size: 21px;
            font-weight: 600;
            line-height: 1.6;
            color: #064e3b;
            margin-top: 8px;
            box-shadow: 0 4px 14px rgba(16, 185, 129, 0.12);
        }
        .simple-guide {
            background: #ffffff;
            border: 1px solid #cbd5e1;
            border-radius: 16px;
            padding: 20px 24px;
            font-size: 19px;
            font-weight: 600;
            line-height: 1.8;
            color: #334155;
            margin-top: 8px;
            box-shadow: 0 2px 10px rgba(15, 23, 42, 0.05);
        }
        .stButton > button {
            height: 64px !important;
            font-size: 19px !important;
            font-weight: 700 !important;
            border-radius: 14px !important;
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1.5px solid #cbd5e1 !important;
            box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04) !important;
            transition: all 0.18s ease !important;
        }
        .stButton > button:hover {
            border-color: #2563eb !important;
            background-color: #eff6ff !important;
            color: #1e3a8a !important;
        }
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #1d4ed8 0%, #2563eb 100%) !important;
            color: #ffffff !important;
            border: none !important;
            box-shadow: 0 6px 16px rgba(37, 99, 235, 0.28) !important;
        }
        div[data-testid="stRadio"] > div {
            justify-content: center;
        }
        </style>
        """, unsafe_allow_html=True)

        st.markdown("""
        <div class="simple-banner">
            <div style="font-size: 30px; font-weight: 900; letter-spacing: 0.5px;">🎙️ LINGUAVA — Simple</div>
            <div style="font-size: 16px; color: #dbeafe; margin-top: 4px;">Easy Voice Assistant • Clear Text • Natural Slower Voice</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="simple-step">STEP 1 • CHOOSE YOUR LANGUAGE</div>', unsafe_allow_html=True)
        cols = st.columns(3)
        for idx, lang_name in enumerate(LANGUAGES.keys()):
            with cols[idx % 3]:
                label = f"✅ {lang_name}" if lang_name == st.session_state.lang else lang_name
                if st.button(label, use_container_width=True, key=f"b_lang_{idx}"):
                    st.session_state.lang = lang_name
                    st.session_state.text_lang = lang_name
                    st.session_state.history = []
                    st.session_state.last_reply = ""
                    st.session_state.last_audio = None
                    st.rerun()

        st.markdown('<div class="simple-step">STEP 2 • SPEAK OR TAP A SAMPLE</div>', unsafe_allow_html=True)
        audio_data = st.audio_input("Tap the microphone button to speak")
        if audio_data is not None:
            with st.spinner("Listening carefully..."):
                with tempfile.NamedTemporaryFile(delete=False, suffix=".wav") as f:
                    f.write(audio_data.getvalue())
                    wav_path = f.name
                segments, _ = load_whisper().transcribe(wav_path, language=current["whisper"])
                transcribed = " ".join(s.text.strip() for s in segments).strip()
                os.remove(wav_path)
                if transcribed:
                    st.session_state.query = transcribed
                    st.success(f"Heard: {transcribed}")

        if st.button(f"⚡ Sample: {current['sample']}", use_container_width=True):
            st.session_state.query = current["sample"]
            mp3_path = f"cache/{current['code']}.mp3"
            st.session_state.last_reply = current["cached_reply"]
            st.session_state.last_audio = (
                mp3_path if os.path.exists(mp3_path)
                else synthesize_natural_voice(current["cached_reply"], current["edge_voice"], current["espeak"], True)
            )
            st.rerun()

        st.session_state.text_lang = st.selectbox(
            "Reply Text Language (Optional — choose a different language for the answer)",
            list(LANGUAGES.keys()),
            index=list(LANGUAGES.keys()).index(st.session_state.text_lang),
            key="simple_text_lang_select",
        )
        text_target = LANGUAGES[st.session_state.text_lang]
        st.markdown('<div style="margin-top:8px; font-weight:700; color:#334155;">Quick Topics (Tap one):</div>', unsafe_allow_html=True)
        qt1, qt2, qt3 = st.columns(3)
        with qt1:
            if st.button("🌾 Farming", use_container_width=True, key="qt_farm"):
                st.session_state.query = "How can farmers apply for crop subsidies and fertilizer support?"
                st.rerun()
        with qt2:
            if st.button("🏥 Healthcare", use_container_width=True, key="qt_health"):
                st.session_state.query = "What documents are needed for Ayushman Bharat health card?"
                st.rerun()
        with qt3:
            if st.button("👵 Pension", use_container_width=True, key="qt_pension"):
                st.session_state.query = "How can senior citizens apply for a monthly pension?"
                st.rerun()

        user_query = st.text_input("Or type your question here:", value=st.session_state.query)
        simple_speed = st.radio(
            "Voice Speed",
            ["🐢 Slow (0.8x — Easy)", "🐇 Normal (1.0x)"],
            horizontal=True,
            key="simple_voice_speed",
        )
        is_slow = simple_speed.startswith("🐢")

        if st.button("🔊 Get Answer", type="primary", use_container_width=True) and user_query.strip():
            if user_query.strip() == current["sample"] and os.path.exists(f"cache/{current['code']}.mp3"):
                st.session_state.last_reply = current["cached_reply"]
                st.session_state.last_audio = f"cache/{current['code']}.mp3"
            else:
                with st.spinner("Preparing your answer..."):
                    recent_history = st.session_state.history[-4:]
                    forced_prompt = f"{user_query}\n\nIMPORTANT: Reply ONLY in {st.session_state.text_lang}. Do NOT use English words or English sentences."
                    messages = [{"role": "system", "content": text_target["prompt"]}] + recent_history + [{"role": "user", "content": forced_prompt}]
                    try:
                        res = ollama.chat(model="linguava-ai", messages=messages)
                        reply = res["message"]["content"]
                        st.session_state.history.append({"role": "user", "content": user_query})
                        st.session_state.history.append({"role": "assistant", "content": reply})
                    except Exception:
                        reply = current["cached_reply"]
                    st.session_state.last_reply = reply
                    st.session_state.last_audio = synthesize_natural_voice(
                        reply, text_target["edge_voice"], text_target["espeak"], is_slow
                    )
            st.rerun()

        st.markdown('<div class="simple-step">STEP 3 • ASSISTANT REPLY</div>', unsafe_allow_html=True)
        if st.session_state.last_reply:
            st.markdown(f'<div class="simple-reply">{st.session_state.last_reply}</div>', unsafe_allow_html=True)
            if st.session_state.last_audio and os.path.exists(st.session_state.last_audio):
                fmt = "audio/mp3" if st.session_state.last_audio.endswith(".mp3") else "audio/wav"
                st.audio(st.session_state.last_audio, format=fmt, autoplay=True)
        else:
            st.markdown(
                '<div class="simple-guide">1️⃣ Pick your language above<br>2️⃣ Press the mic and speak (or tap Sample)<br>3️⃣ Listen to the voice reply here</div>',
                unsafe_allow_html=True,
            )

# ===========================================================================
# TAB 2: VOICESEED ARCHIVE (Offline SQLite Oral Heritage Capture & Review)
# ===========================================================================
else:
    st.markdown("""
    <style>
    
        .stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3,
        .stApp span, .stApp div[data-testid="stMarkdownContainer"],
        div[data-testid="stRadio"] label, div[data-testid="stRadio"] span,
        div[data-testid="stSelectbox"] label, div[data-testid="stTextInput"] label,
        div[data-testid="stCheckbox"] label, div[data-testid="stAudioInput"] label {
            color: #0f172a !important;
        }
        div[data-testid="stTextInput"] input,
        div[data-testid="stSelectbox"] > div > div {
            background-color: #ffffff !important;
            color: #0f172a !important;
            border: 1.5px solid #cbd5e1 !important;
        }
        .simple-banner, .simple-banner * {
            color: #ffffff !important;
        }
        .simple-step {
            color: #1e3a8a !important;
        }
        .vs-banner, .vs-banner * {
            color: #ffffff !important;
        }

    .stApp {
        background-color: #f8fafc;
        color: #0f172a;
    }
    .vs-banner {
        background: linear-gradient(135deg, #065f46 0%, #059669 100%);
        color: #ffffff;
        padding: 20px 24px;
        border-radius: 18px;
        box-shadow: 0 8px 20px rgba(6, 95, 70, 0.18);
        margin-bottom: 18px;
    }
    .vs-card {
        background: #ffffff;
        border: 1px solid #cbd5e1;
        border-left: 6px solid #059669;
        border-radius: 14px;
        padding: 14px 18px;
        margin-bottom: 12px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stRadio"] > div {
        justify-content: center;
    }
    </style>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="vs-banner">
        <div style="font-size: 28px; font-weight: 900;">🌱 VoiceSeed Heritage Archive</div>
        <div style="font-size: 15px; color: #d1fae5; margin-top: 4px;">
            Script-Optional Oral Documentation • Local SQLite Storage • Community Verification
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("1. Capture a Spoken Entry")
    vs_lang = st.selectbox("Language Node", VOICESEED_NODES)
    col_a, col_b = st.columns(2)
    with col_a:
        concept_label = st.text_input("Concept / Word Label", placeholder="e.g., Greeting / Tea Leaf / Water")
    with col_b:
        speaker_variant = st.text_input("Region / Speaker Variant (optional)", placeholder="e.g., Coonoor Elder / Kotagiri")

    meaning_text = st.text_input("Meaning in Tamil or English", placeholder="e.g., வணக்கம் / Hello")
    vs_audio = st.audio_input("Record native pronunciation")
    consent_ok = st.checkbox("Contributor consented to archive this recording for community learning", value=True)

    if st.button("💾 Save to Local VoiceSeed Archive", type="primary", use_container_width=True):
        if vs_audio is None or not concept_label.strip() or not meaning_text.strip():
            st.warning("Please record audio and fill in both Concept Label and Meaning.")
        elif not consent_ok:
            st.warning("Please confirm contributor consent before saving.")
        else:
            entry_id = str(uuid.uuid4())[:8]
            wav_file = os.path.join(AUDIO_DIR, f"{entry_id}.wav")
            with open(wav_file, "wb") as f:
                f.write(vs_audio.getvalue())
            conn = sqlite3.connect(DB_PATH)
            conn.execute(
                """
                INSERT INTO entries (id, language, concept_label, meaning_en_ta, speaker_variant, consent_ok, status, audio_path, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entry_id,
                    vs_lang,
                    concept_label.strip(),
                    meaning_text.strip(),
                    speaker_variant.strip() or "Default",
                    1,
                    "Pending Review",
                    wav_file,
                    datetime.now().strftime("%Y-%m-%d %H:%M"),
                ),
            )
            conn.commit()
            conn.close()
            st.success(f"Saved '{concept_label.strip()}' offline to SQLite ({entry_id})!")
            st.rerun()

    st.divider()
    st.subheader("2. Community Archive & Moderation")
    top_c1, top_c2 = st.columns([2, 1])
    with top_c1:
        search_q = st.text_input("Search by word, meaning, or dialect", placeholder="Type to filter...")
    with top_c2:
        filter_lang = st.selectbox("Filter by Language", ["All Languages"] + VOICESEED_NODES)

    ctrl_c1, ctrl_c2 = st.columns([1, 1])
    with ctrl_c1:
        group_by_concept = st.toggle("🗂️ Group by Concept (Variants)", value=True)

    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, language, concept_label, meaning_en_ta, speaker_variant, status, audio_path, created_at FROM entries ORDER BY created_at DESC"
    ).fetchall()
    conn.close()

    with ctrl_c2:
        csv_buf = io.StringIO()
        writer = csv.writer(csv_buf)
        writer.writerow(["ID", "Language", "Concept", "Meaning", "Speaker_Variant", "Status", "Audio_Path", "Created_At"])
        writer.writerows(rows)
        st.download_button(
            "📥 Export CSV Dataset",
            data=csv_buf.getvalue().encode("utf-8"),
            file_name="voiceseed_archive.csv",
            mime="text/csv",
            use_container_width=True,
        )

    shown = 0
    filtered_rows = []
    for r in rows:
        r_id, r_lang, r_concept, r_meaning, r_var, r_status, r_path, r_time = r
        if filter_lang != "All Languages" and r_lang != filter_lang:
            continue
        blob = f"{r_lang} {r_concept} {r_meaning} {r_var}".lower()
        if search_q.strip() and search_q.strip().lower() not in blob:
            continue
        filtered_rows.append(r)

    if group_by_concept and filtered_rows:
        grouped = {}
        for r in filtered_rows:
            key = (r[2].strip().lower(), r[1])
            grouped.setdefault(key, []).append(r)
        for (_, grp_lang), items in grouped.items():
            shown += len(items)
            concept_title = items[0][2]
            st.markdown(f"#### 🗣️ {concept_title} — *{grp_lang}* ({len(items)} variant{'s' if len(items) > 1 else ''})")
            for r_id, r_lang, r_concept, r_meaning, r_var, r_status, r_path, r_time in items:
                badge_color = "#059669" if r_status == "Verified" else "#d97706"
                st.markdown(
                    f"""
                    <div class="vs-card">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <strong>Variant: {r_var}</strong>
                            <span style="background:{badge_color}; color:white; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:700;">{r_status}</span>
                        </div>
                        <div style="font-size:14px; color:#334155; margin-top:4px;">
                            <b>Meaning:</b> {r_meaning} &nbsp;|&nbsp; <b>ID:</b> {r_id} • {r_time}
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                if os.path.exists(r_path):
                    st.audio(r_path, format="audio/wav")
                next_status = "Verified" if r_status != "Verified" else "Pending Review"
                btn_label = "✅ Verify" if next_status == "Verified" else "↩ Unverify"
                if st.button(btn_label, key=f"grp_mod_{r_id}"):
                    conn = sqlite3.connect(DB_PATH)
                    conn.execute("UPDATE entries SET status = ? WHERE id = ?", (next_status, r_id))
                    conn.commit()
                    conn.close()
                    st.rerun()
        filtered_rows = []  # skip flat loop below
    for r_id, r_lang, r_concept, r_meaning, r_var, r_status, r_path, r_time in filtered_rows:
        if filter_lang != "All Languages" and r_lang != filter_lang:
            continue
        blob = f"{r_lang} {r_concept} {r_meaning} {r_var}".lower()
        if search_q.strip() and search_q.strip().lower() not in blob:
            continue
        shown += 1
        badge_color = "#059669" if r_status == "Verified" else "#d97706"
        st.markdown(
            f"""
            <div class="vs-card">
                <div style="display:flex; justify-content:space-between; align-items:center;">
                    <strong style="font-size:18px;">{r_concept}</strong>
                    <span style="background:{badge_color}; color:white; padding:2px 10px; border-radius:999px; font-size:12px; font-weight:700;">{r_status}</span>
                </div>
                <div style="font-size:14px; color:#334155; margin-top:4px;">
                    <b>Meaning:</b> {r_meaning} &nbsp;|&nbsp; <b>Language:</b> {r_lang} &nbsp;|&nbsp; <b>Variant:</b> {r_var}
                </div>
                <div style="font-size:12px; color:#64748b; margin-top:2px;">ID: {r_id} • Recorded: {r_time}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if os.path.exists(r_path):
            st.audio(r_path, format="audio/wav")

        bc1, bc2 = st.columns([1, 4])
        with bc1:
            next_status = "Verified" if r_status != "Verified" else "Pending Review"
            btn_label = "✅ Verify" if next_status == "Verified" else "↩ Unverify"
            if st.button(btn_label, key=f"mod_{r_id}"):
                conn = sqlite3.connect(DB_PATH)
                conn.execute("UPDATE entries SET status = ? WHERE id = ?", (next_status, r_id))
                conn.commit()
                conn.close()
                st.rerun()

    if shown == 0:
        st.info("No archived recordings yet. Record your first oral word above to see it saved offline!")


# --- Load custom ChatGPT/Gemini/Siri theme + Modern input text fix ---
from pathlib import Path as _Path
_css_path = _Path("ui_theme.css")
if _css_path.exists():
    st.markdown(f"<style>{_css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
st.markdown("""<style>
.stTextInput input, .stTextInput input:focus, .stTextArea textarea {
    color: #f8fafc !important;
    -webkit-text-fill-color: #f8fafc !important;
    caret-color: #38bdf8 !important;
    background-color: rgba(30, 41, 59, 0.85) !important;
}
.stTextInput input::placeholder, .stTextArea textarea::placeholder {
    color: #94a3b8 !important;
    -webkit-text-fill-color: #94a3b8 !important;
}
</style>""", unsafe_allow_html=True)


# ===== Local Storage (chat_history.json) & Previous Chat Preview =====
import json as _json
from datetime import datetime as _dt
from pathlib import Path as _HistPath

_HISTORY_FILE = _HistPath("chat_history.json")

def load_local_chat_history():
    try:
        if _HISTORY_FILE.exists():
            data = _json.loads(_HISTORY_FILE.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []

def save_local_chat_history(messages):
    try:
        _HISTORY_FILE.write_text(
            _json.dumps(messages, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
    except Exception:
        pass

# Sync current session messages to local storage automatically (uses st.session_state.history)
if "history" in st.session_state and st.session_state.history:
    save_local_chat_history(st.session_state.history)
elif "messages" in st.session_state and st.session_state["messages"]:
    save_local_chat_history(st.session_state["messages"])

_saved_msgs = load_local_chat_history()

with st.expander(f"🕒 Previous Chat Preview ({len(_saved_msgs)} saved offline)", expanded=False):
    col_reload, = st.columns([1])
    with col_reload:
        if st.button("Load Saved Chat", key="btn_load_local_chat"):
            st.session_state.history = list(_saved_msgs)
            st.rerun()

    if not _saved_msgs:
        st.caption("No saved conversations yet. Start chatting to save offline.")
    else:
        for _idx, _m in enumerate(reversed(_saved_msgs[-20:]), 1):
            _role = _m.get("role", "user").capitalize()
            _content = str(_m.get("content", "")).strip()
            _icon = "🧑" if _role.lower() == "user" else "✨"
            st.markdown(f"**{_icon} {_role}:** {_content}")
