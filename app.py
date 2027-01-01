import json
import os
from uuid import uuid4

import streamlit as st
from langgraph.types import Command

from talent_scout.graph import build_graph
from talent_scout.models import SearchPlan

# Streamlit Cloud exposes deployment secrets through st.secrets rather than a .env file.
try:
    for key, value in st.secrets.items():
        os.environ.setdefault(key, str(value))
except Exception:
    pass

st.set_page_config(
    page_title="Talent Market Scout",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.title("Talent Market Scout")
st.markdown(
    """
    <style>
    :root { --text-color: #171827; }
    body, [data-testid="stAppViewContainer"] { color: #171827; }
    [data-testid="stAppViewContainer"] { background: #f7f8fc; }
    [data-testid="stHeader"] { background: rgba(247,248,252,.86); }
    .hero { padding: 1rem 0 1.4rem; }
    .eyebrow { color: #5b5bd6; font-size: .78rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; }
    .hero h1 { margin: .35rem 0 .4rem; font-size: 2.35rem; letter-spacing: -.04em; color: #171827; }
    .hero p { color: #5d6275; font-size: 1.05rem; max-width: 680px; }
    .panel { background: white; border: 1px solid #e7e9f2; border-radius: 16px;
      padding: 1rem 1.1rem; box-shadow: 0 5px 18px rgba(34,39,67,.04); }
    .metric-label { color: #70758a; font-size: .78rem; text-transform: uppercase; letter-spacing: .06em; }
    .metric-value { color: #171827; font-size: 1.55rem; font-weight: 700; margin-top: .2rem; }
    .muted { color: #70758a; font-size: .88rem; }
    .outlook-card { background: #0b3d2e; border-radius: 14px; padding: 1rem 1.2rem; margin: .5rem 0 1.2rem; }
    .outlook-label { color: #b8f3d7 !important; font-size: .78rem; letter-spacing: .08em; text-transform: uppercase; }
    .outlook-value { color: #ffffff !important; font-size: 1.35rem; font-weight: 750; margin-top: .25rem; }
    [data-testid="stAppViewContainer"] h1,
    [data-testid="stAppViewContainer"] h2,
    [data-testid="stAppViewContainer"] h3,
    [data-testid="stAppViewContainer"] h4,
    [data-testid="stAppViewContainer"] p,
    [data-testid="stAppViewContainer"] label,
    [data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] {
      color: #171827 !important;
    }
    [data-testid="stAppViewContainer"] [data-testid="stMarkdownContainer"] a {
      color: #4f46c5 !important;
    }
    [data-testid="stAppViewContainer"] [data-baseweb="tab"] {
      color: #5d6275 !important;
    }
    [data-testid="stStatusWidget"] summary,
    [data-testid="stStatusWidget"] p {
      color: #171827 !important;
    }
    section[data-testid="stSidebar"],
    div[data-testid="stSidebar"],
    div[data-testid="stSidebar"] > div:first-child {
      background: #ffffff !important;
      border-right: 1px solid #e7e9f2;
    }
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3,
    section[data-testid="stSidebar"] p,
    section[data-testid="stSidebar"] label,
    section[data-testid="stSidebar"] [data-testid="stCaptionContainer"] *,
    section[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] * {
      color: #171827 !important;
      opacity: 1 !important;
    }
    section[data-testid="stSidebar"] [data-testid="stCodeBlock"],
    section[data-testid="stSidebar"] [data-testid="stCodeBlock"] * {
      color: #ffffff !important;
      background: #171827 !important;
    }
    section[data-testid="stSidebar"] hr { border-color: #d5d8e5 !important; }
    div[data-testid="stSidebar"] input,
    div[data-testid="stSidebar"] textarea {
      color: #171827 !important;
      background: #ffffff !important;
      caret-color: #171827 !important;
    }
    div[data-testid="stSidebar"] .stButton > button {
      color: #ffffff !important;
      background: #171827 !important;
    }
    div[data-testid="stSidebar"] .stButton > button:disabled {
      color: #5d6275 !important;
      background: #e7e9f2 !important;
    }
    .stButton > button, .stDownloadButton > button {
      border-radius: 10px;
      font-weight: 650;
      color: #ffffff !important;
      background: #171827 !important;
      border: 1px solid #171827 !important;
    }
    .stButton > button p, .stDownloadButton > button p,
    .stButton > button span, .stDownloadButton > button span {
      color: #ffffff !important;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
      background: #34375c !important;
      border-color: #34375c !important;
    }
    .stButton > button:disabled, .stDownloadButton > button:disabled {
      color: #5d6275 !important;
      background: #e7e9f2 !important;
      border-color: #d5d8e5 !important;
    }
    /* Final palette: calm light surfaces, navy text, and one purple action accent. */
    .stApp, [data-testid="stAppViewContainer"] { background: #f6f7fb !important; }
    [data-testid="stMainBlockContainer"] { max-width: 1180px; padding-top: 2.2rem; }
    [data-testid="stSidebar"] { background: #ffffff !important; }
    [data-testid="stSidebar"] [data-testid="stForm"] {
      background: #f8f9fd; border: 1px solid #e3e6f0; border-radius: 14px; padding: 1rem;
    }
    [data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea,
    [data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea {
      border: 1px solid #cfd4e3 !important; border-radius: 10px !important;
      background: #ffffff !important; color: #171827 !important; font-size: .96rem;
    }
    [data-testid="stSidebar"] input:focus, [data-testid="stSidebar"] textarea:focus,
    [data-testid="stTextInput"] input:focus, [data-testid="stTextArea"] textarea:focus {
      border-color: #5b5bd6 !important; box-shadow: 0 0 0 2px rgba(91,91,214,.16) !important;
    }
    .stButton > button, .stDownloadButton > button {
      min-height: 2.7rem; background: #5146c7 !important; border-color: #5146c7 !important;
      box-shadow: 0 5px 12px rgba(81,70,199,.18);
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
      background: #4036a8 !important; border-color: #4036a8 !important;
    }
    [data-testid="stSidebar"] .stButton > button {
      background: #5146c7 !important; border-color: #5146c7 !important;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
      background: #4036a8 !important; border-color: #4036a8 !important;
    }
    .stButton > button:disabled, .stDownloadButton > button:disabled {
      background: #e4e6ef !important; border-color: #d4d8e5 !important;
      color: #697086 !important; box-shadow: none;
    }
    [data-testid="stStatusWidget"] {
      background: #ffffff !important; border: 1px solid #dfe3ee !important; border-radius: 12px;
    }
    [data-baseweb="tab-list"] { gap: .35rem; border-bottom: 1px solid #dfe3ee; }
    [data-baseweb="tab"] { color: #697086 !important; font-weight: 600; }
    [aria-selected="true"][data-baseweb="tab"] { color: #5146c7 !important; }
    [data-testid="stAlert"] { border-radius: 12px; }
    code { color: #3f3a9e !important; background: #eef0ff !important; }
    h1 {
      color: #111426 !important; font-size: clamp(2.25rem, 4vw, 3.35rem) !important;
      font-weight: 800 !important; letter-spacing: -.055em !important; line-height: 1.05 !important;
      margin-bottom: .4rem !important;
    }
    .hero { border-bottom: 1px solid #e4e7f0; margin-bottom: 1.5rem; padding-bottom: 1.5rem; }
    .hero p { color: #596176 !important; font-size: 1.02rem; line-height: 1.65; }
    .trust-row { display:flex; gap:.55rem; align-items:center; flex-wrap:wrap; margin:-.55rem 0 1.35rem; }
    .trust-pill { display:inline-flex; align-items:center; gap:.35rem; padding:.35rem .65rem;
      border:1px solid #dfe3ee; border-radius:999px; background:#fff; color:#596176;
      font-size:.78rem; font-weight:650; }
    .trust-dot { width:.42rem; height:.42rem; border-radius:50%; background:#5146c7; }
    .workflow-strip { display:grid; grid-template-columns:repeat(3,1fr); gap:.8rem; margin:0 0 1.55rem; }
    .workflow-step { background:#fff; border:1px solid #e1e5ef; border-radius:12px; padding:.85rem .95rem; }
    .workflow-step strong { display:block; color:#27304a; font-size:.9rem; margin-bottom:.2rem; }
    .workflow-step span { color:#697086; font-size:.8rem; line-height:1.4; }
    .workflow-number { color:#5146c7; font-size:.7rem; font-weight:800; letter-spacing:.1em; }
    .empty-state { margin-top:.35rem; padding:1.1rem 1.2rem; border:1px solid #dfe3f1; border-radius:16px;
      background:linear-gradient(135deg, rgba(255,255,255,.96), rgba(244,244,255,.82)); }
    .empty-state-title { color:#20243b; font-size:1.02rem; font-weight:750; margin-bottom:.8rem; }
    .empty-state-grid { display:grid; grid-template-columns:repeat(3,1fr); gap:.65rem; }
    .empty-state-item { padding:.7rem .75rem; border-radius:11px; background:rgba(255,255,255,.72); border:1px solid #e6e8f3; }
    .empty-state-item strong { display:block; color:#303654; font-size:.86rem; margin-bottom:.18rem; }
    .empty-state-item span { color:#737b91; font-size:.77rem; line-height:1.4; }
    .provider-badge { display:flex; align-items:center; gap:.6rem; padding:.78rem .85rem;
      border-radius:12px; color:#ffffff !important; background:linear-gradient(135deg,#20243b,#29204c);
      border:1px solid rgba(255,255,255,.08); box-shadow:0 8px 18px rgba(32,36,59,.14); }
    .provider-mark { display:grid; place-items:center; width:1.7rem; height:1.7rem; border-radius:8px;
      color:#fff; background:linear-gradient(135deg,#ff4d6d,#8b5cf6); font-size:.72rem; font-weight:800; }
    .provider-copy strong { display:block; color:#fff !important; font-size:.86rem; }
    .provider-copy span { display:block; color:#c9cce0 !important; font-size:.72rem; margin-top:.1rem; }
    .live-sticker { display:inline-flex; align-items:center; gap:.45rem; padding:.38rem .7rem;
      border:1px solid #d8d8f5; border-radius:999px; background:rgba(255,255,255,.78);
      color:#5146c7; font-size:.68rem; font-weight:800; letter-spacing:.1em;
      box-shadow:0 5px 14px rgba(81,70,199,.08); }
    .live-sticker-dot { width:.48rem; height:.48rem; border-radius:50%; background:#27ae86;
      box-shadow:0 0 0 4px rgba(39,174,134,.12); animation:scout-live-pulse 2.2s ease-in-out infinite; }
    /* Portfolio polish: restrained gradients, depth, and clear interaction states. */
    [data-testid="stAppViewContainer"] {
      background:
        radial-gradient(circle at 8% 0%, rgba(99,102,241,.10), transparent 28rem),
        radial-gradient(circle at 92% 12%, rgba(20,184,166,.08), transparent 26rem), #f6f7fb !important;
    }
    [data-testid="stAppViewContainer"]::before,
    [data-testid="stAppViewContainer"]::after {
      content:""; position:fixed; z-index:0; pointer-events:none; border-radius:50%; filter:blur(2px);
    }
    [data-testid="stAppViewContainer"]::before { width:20rem; height:20rem; top:8rem; right:-9rem;
      background:radial-gradient(circle, rgba(112,104,230,.13), rgba(112,104,230,0) 68%);
      animation:scout-orb-drift 12s ease-in-out infinite; }
    [data-testid="stAppViewContainer"]::after { width:16rem; height:16rem; bottom:-5rem; left:28%;
      background:radial-gradient(circle, rgba(39,174,134,.09), rgba(39,174,134,0) 68%);
      animation:scout-orb-drift 15s ease-in-out -4s infinite reverse; }
    [data-testid="stMainBlockContainer"], [data-testid="stSidebar"] { position:relative; z-index:1; }
    [data-testid="stMainBlockContainer"] { padding-bottom: 4rem; }
    [data-testid="stSidebar"] {
      box-shadow: 10px 0 30px rgba(25,32,61,.045);
    }
    [data-testid="stSidebar"] [data-testid="stTextInput"] input::placeholder,
    [data-testid="stSidebar"] [data-testid="stTextArea"] textarea::placeholder {
      color: #7d8498 !important; opacity: 1 !important;
    }
    [data-testid="stSidebar"] button[kind="primary"],
    [data-testid="stSidebar"] .stButton > button {
      color: #ffffff !important;
      background: linear-gradient(135deg, #5b55d9 0%, #4338b8 100%) !important;
    }
    [data-testid="stSidebar"] [data-testid="stCodeBlock"],
    [data-testid="stSidebar"] [data-testid="stCodeBlock"] pre {
      background: #20243b !important; border-radius: 10px !important;
    }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] * {
      color:#697086 !important; opacity:1 !important;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-badge,
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-copy strong {
      color:#ffffff !important;
    }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-copy span {
      color:#c9cce0 !important;
    }
    .hero h1 { text-shadow: 0 8px 24px rgba(81,70,199,.10); }
    .panel, .workflow-step, .trust-pill {
      background: rgba(255,255,255,.88);
      backdrop-filter: blur(10px);
    }
    .stButton > button, .stDownloadButton > button {
      background: linear-gradient(135deg, #5b55d9 0%, #4338b8 100%) !important;
      border: 0 !important;
      box-shadow: 0 9px 20px rgba(81,70,199,.24);
      transition: transform .15s ease, box-shadow .15s ease, filter .15s ease;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
      filter: brightness(1.06);
      transform: translateY(-1px);
      box-shadow: 0 12px 25px rgba(81,70,199,.30);
    }
    .stButton > button:focus-visible, .stDownloadButton > button:focus-visible {
      outline: 3px solid rgba(91,85,217,.28) !important;
      outline-offset: 2px;
    }
    [data-baseweb="tab-list"] { background: rgba(255,255,255,.55); border-radius: 12px 12px 0 0; padding: .2rem .35rem 0; }
    [aria-selected="true"][data-baseweb="tab"] { background: #eef0ff; border-radius: 8px 8px 0 0; }
    .outlook-card { box-shadow: 0 12px 24px rgba(11,61,46,.16); }
    @keyframes scout-fade-up {
      from { opacity: 0; transform: translateY(10px); }
      to { opacity: 1; transform: translateY(0); }
    }
    @keyframes scout-soft-pulse {
      0%, 100% { box-shadow: 0 12px 24px rgba(11,61,46,.14); }
      50% { box-shadow: 0 16px 30px rgba(11,61,46,.21); }
    }
    @keyframes scout-live-pulse {
      0%, 100% { opacity:1; transform:scale(1); }
      50% { opacity:.58; transform:scale(.82); }
    }
    @keyframes scout-orb-drift {
      0%, 100% { transform:translate3d(0,0,0); }
      50% { transform:translate3d(-18px,14px,0); }
    }
    .hero, .trust-row, .workflow-strip, .outlook-card, [data-testid="stTabs"] {
      animation: scout-fade-up .55s cubic-bezier(.22,1,.36,1) both;
    }
    .workflow-step:nth-child(2) { animation-delay: .08s; }
    .workflow-step:nth-child(3) { animation-delay: .16s; }
    .panel { animation: scout-fade-up .5s cubic-bezier(.22,1,.36,1) both; }
    .outlook-card { animation: scout-fade-up .55s cubic-bezier(.22,1,.36,1) both, scout-soft-pulse 4s ease-in-out 1s infinite; }
    .trust-pill, .workflow-step, .panel {
      transition: background-color .2s ease, border-color .2s ease, transform .2s ease, box-shadow .2s ease;
    }
    .trust-pill:hover, .workflow-step:hover {
      background: #fbfbff;
      border-color: #c9c9f2;
      transform: translateY(-2px);
      box-shadow: 0 10px 22px rgba(25,32,61,.08);
    }
    @media (prefers-reduced-motion: reduce) {
      *, *::before, *::after { animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; }
    }
    /* Bright professional palette */
    [data-testid="stAppViewContainer"], .stApp {
      background:
        radial-gradient(circle at 12% 6%, rgba(255,77,109,.16), transparent 23rem),
        radial-gradient(circle at 88% 9%, rgba(34,211,238,.18), transparent 25rem),
        linear-gradient(135deg, #fbf9ff 0%, #f4fbff 52%, #fff9f4 100%) !important;
    }
    h1 { background:linear-gradient(100deg, #5b21b6 0%, #db2777 48%, #0891b2 100%);
      -webkit-background-clip:text; background-clip:text; color:transparent !important; }
    .eyebrow { color:#7c3aed !important; }
    .live-sticker { color:#c026d3; border-color:#f0abfc; background:linear-gradient(135deg,#fff1fb,#effcff); }
    .workflow-step:nth-child(1) { border-top:3px solid #ff4d6d; }
    .workflow-step:nth-child(2) { border-top:3px solid #06b6d4; }
    .workflow-step:nth-child(3) { border-top:3px solid #8b5cf6; }
    .workflow-number { color:#db2777; }
    .trust-pill { border-color:#d8ccff; background:linear-gradient(135deg,#ffffff,#f5f1ff); }
    .trust-pill:nth-child(2) { border-color:#b7edf5; }
    .empty-state { border-color:#ddd6fe; background:linear-gradient(135deg,rgba(255,241,248,.95),rgba(239,252,255,.9)); }
    .empty-state-item:nth-child(1) { border-left:3px solid #ff4d6d; }
    .empty-state-item:nth-child(2) { border-left:3px solid #06b6d4; }
    .empty-state-item:nth-child(3) { border-left:3px solid #8b5cf6; }
    .stButton > button, .stDownloadButton > button,
    [data-testid="stSidebar"] button[kind="primary"], [data-testid="stSidebar"] .stButton > button {
      background:linear-gradient(110deg,#ff4d6d 0%,#db2777 45%,#7c3aed 100%) !important;
      box-shadow:0 10px 24px rgba(219,39,119,.28) !important;
    }
    button[kind="primary"], button[kind="primary"] * { color:#ffffff !important; }
    .outlook-card { background:linear-gradient(120deg,#075985,#047857) !important; }
    @media (max-width: 760px) {
      [data-testid="stMainBlockContainer"] { padding: 1.1rem .9rem 2rem; }
      [data-testid="stSidebar"] { min-width: 280px; max-width: 320px; }
      h1 { font-size: 2.15rem !important; }
      .hero { padding-bottom: 1rem; margin-bottom: 1rem; }
      .hero p { font-size: .96rem; }
      .empty-state-grid { grid-template-columns:1fr; }
    }
    .eyebrow { color: #5146c7 !important; font-size: .7rem; letter-spacing: .16em; }
    .panel { border-color: #e1e5ef; box-shadow: 0 10px 28px rgba(25,32,61,.06);
      transition: transform .15s ease, box-shadow .15s ease; }
    .panel:hover { transform: translateY(-2px); box-shadow: 0 14px 32px rgba(25,32,61,.1); }
    .metric-label { color: #697086 !important; font-weight: 650; }
    .metric-value { color: #111426 !important; font-size: 1.7rem; }
    [data-testid="stMarkdownContainer"] h2 { color: #111426 !important; font-size: 1.45rem; letter-spacing: -.025em; }
    [data-testid="stMarkdownContainer"] h3 { color: #27304a !important; font-size: 1.12rem; }
    [data-testid="stMarkdownContainer"] ul { padding-left: 1.25rem; }
    [data-testid="stMarkdownContainer"] li { color: #3f475b !important; line-height: 1.6; }
    [data-testid="stSidebar"] { min-width: 320px; max-width: 360px; }
    [data-testid="stSidebar"] h2 { color: #111426 !important; font-size: 1.25rem; letter-spacing: -.02em; }
    /* A cohesive palette and explicit contrast for Streamlit's light and dark themes. */
    .stApp, [data-testid="stAppViewContainer"] {
      background: radial-gradient(ellipse at 95% 0%, #d8eff0 0, transparent 38%),
        radial-gradient(ellipse at 40% 0%, #ebe5fb 0, transparent 42%), #f8f9fc !important;
    }
    [data-testid="stHeader"] { background: rgba(248,249,252,.88) !important; }
    [data-testid="stAppViewContainer"]::before,
    [data-testid="stAppViewContainer"]::after { display:none; }
    [data-testid="stMainBlockContainer"] { max-width: 1100px; padding-top: 2.8rem; }
    [data-testid="stMain"] h1 {
      background:none; color:#17233b !important; -webkit-text-fill-color:#17233b;
      font-size:clamp(2.35rem,4.2vw,3.5rem) !important; font-weight:750 !important;
      letter-spacing:-.045em !important;
    }
    .hero { margin-top:.4rem; padding:0 0 1.6rem; border-color:#dfe5ed; }
    .hero p { max-width:650px; color:#53617a !important; line-height:1.7; }
    .eyebrow { color:#365f80 !important; margin-top:1rem; }
    .live-sticker { background:#e9f6f1; border-color:#b9dfd0; color:#17694d;
      box-shadow:none; letter-spacing:.08em; }
    .live-sticker-dot { background:#1b8d67; }
    .trust-row { margin:0 0 1.35rem; }
    .trust-pill, .trust-pill:nth-child(2) { background:#fff; border-color:#dce4eb;
      color:#46566c; box-shadow:0 2px 8px rgba(32,50,75,.03); }
    .trust-dot { background:#39856d; }
    .workflow-strip { gap:1rem; }
    .workflow-step, .workflow-step:nth-child(n) { background:rgba(255,255,255,.92);
      border:1px solid #dde5eb; border-top:3px solid #5b9b91;
      border-radius:14px; padding:1.15rem; box-shadow:0 6px 24px rgba(32,50,75,.045); }
    .workflow-step:nth-child(2) { border-top-color:#6c7cb9; }
    .workflow-step:nth-child(3) { border-top-color:#c09363; }
    .workflow-step .workflow-number { display:block; color:#426f72; margin-bottom:.45rem; }
    .workflow-step strong { color:#22324b; font-size:.96rem; }
    .workflow-step span { color:#58677d; }
    .empty-state { background:rgba(255,255,255,.8); border:1px solid #dde5eb;
      padding:1.35rem; box-shadow:0 8px 28px rgba(32,50,75,.04); }
    .empty-state-item { background:#f8fafb; border-color:#e3eaee; }
    .empty-state-item:nth-child(n) { border-left:3px solid #8ab4ad; }
    .empty-state-item span { color:#58677d; }
    [data-testid="stSidebar"] { min-width:300px; max-width:360px; }
    [data-testid="stSidebar"] [data-testid="stForm"] { background:#f7fafb; border:1px solid #dce7e6;
      border-radius:16px; padding:1.15rem; }
    [data-testid="stSidebar"] input, [data-testid="stSidebar"] textarea {
      border:1px solid #bdcbd0 !important; border-radius:9px !important; color:#1d3044 !important;
      background:#fff !important; }
    [data-testid="stSidebar"] input::placeholder, [data-testid="stSidebar"] textarea::placeholder {
      color:#66788a !important; opacity:1 !important; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-badge {
      background:#e9f3f1 !important; border:1px solid #cfe3dc; color:#1f4b40 !important; box-shadow:none; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-copy strong { color:#1f4b40 !important; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-copy span { color:#405f57 !important; }
    [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] .provider-mark {
      color:#fff !important; background:#27735f; }
    .stButton > button:not(:disabled), .stDownloadButton > button:not(:disabled),
    [data-testid="stSidebar"] button[kind="primary"]:not(:disabled) {
      background:#285f65 !important; border:1px solid #285f65 !important;
      color:#fff !important; box-shadow:0 5px 15px rgba(40,95,101,.16) !important; }
    .stButton > button:not(:disabled):hover, .stDownloadButton > button:not(:disabled):hover,
    [data-testid="stSidebar"] button[kind="primary"]:not(:disabled):hover {
      background:#1d4c52 !important; border-color:#1d4c52 !important; }
    .stButton > button:disabled, .stDownloadButton > button:disabled,
    [data-testid="stSidebar"] button:disabled { background:#e3e9eb !important;
      border-color:#d3dde0 !important; color:#536773 !important; box-shadow:none !important; }
    .stButton > button:disabled *, .stDownloadButton > button:disabled *,
    [data-testid="stSidebar"] button:disabled * { color:#536773 !important; }
    .outlook-card { background:#1d554b !important; animation:scout-fade-up .4s ease both; }
    .panel { border-color:#dce6e8; }
    [aria-selected="true"][data-baseweb="tab"] { color:#205e5a !important; background:#e9f3f1; }
    @media (max-width:760px) {
      [data-testid="stMainBlockContainer"] { padding:1rem 1rem 2rem; }
      [data-testid="stSidebar"] { min-width:0; max-width:none; }
      .workflow-strip, .empty-state-grid { grid-template-columns:1fr; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)
st.markdown(
    """
    <div class="hero">
      <div class="live-sticker"><span class="live-sticker-dot"></span> LIVE EVIDENCE</div>
      <div class="eyebrow">Talent intelligence · Adzuna evidence</div>
      <p>Turn a hiring request into a concise, evidence-backed view of demand,
      compensation, skills, and hiring difficulty.</p>
    </div>
    """,
    unsafe_allow_html=True,
)
st.markdown(
    """
    <div class="trust-row">
      <span class="trust-pill"><span class="trust-dot"></span>Adzuna evidence</span>
      <span class="trust-pill">Gemini reasoning</span>
      <a class="trust-pill" href="https://github.com/Eshaj20/talent-market-scout/blob/main/README.md" target="_blank">View architecture and code ↗</a>
    </div>
    <div class="workflow-strip">
      <div class="workflow-step"><span class="workflow-number">01 · SCOUT</span><strong>Describe the market</strong><span>Enter a role, location, and optional hiring context.</span></div>
      <div class="workflow-step"><span class="workflow-number">02 · ANALYSE</span><strong>Ground the evidence</strong><span>Fetch, filter, and analyze real job postings.</span></div>
      <div class="workflow-step"><span class="workflow-number">03 · DECIDE</span><strong>Act on the brief</strong><span>Review demand, pay, skills, outlook, and sources.</span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

if "graph" not in st.session_state:
    try:
        st.session_state.graph = build_graph()
    except RuntimeError as exc:
        st.error(f"Checkpoint configuration error: {exc}")
        st.stop()
if "thread_id" not in st.session_state:
    st.session_state.thread_id = st.query_params.get("thread_id", str(uuid4()))
if "research_running" not in st.session_state:
    st.session_state.research_running = False
if "awaiting_interrupt" not in st.session_state:
    st.session_state.awaiting_interrupt = False

# Restore a checkpoint when a user refreshes or reopens a shared thread URL.
if "result" not in st.session_state and st.query_params.get("thread_id"):
    try:
        snapshot = st.session_state.graph.get_state(
            {"configurable": {"thread_id": st.session_state.thread_id}}
        )
        restored = dict(snapshot.values or {})
        interrupts = [item for task in snapshot.tasks for item in getattr(task, "interrupts", ())]
        if interrupts:
            restored["__interrupt__"] = interrupts
        if restored:
            st.session_state.result = restored
            st.session_state.awaiting_interrupt = bool(interrupts)
    except Exception:
        # A missing or expired thread should not prevent a fresh search.
        pass

if not st.session_state.get("result"):
    st.markdown(
        """
        <div class="empty-state">
          <div class="empty-state-title">A market brief built for a decision, not just a search.</div>
          <div class="empty-state-grid">
            <div class="empty-state-item"><strong>Demand signal</strong><span>Relevant posting volume and hiring activity.</span></div>
            <div class="empty-state-item"><strong>Compensation context</strong><span>Advertised salary evidence, normalized annually.</span></div>
            <div class="empty-state-item"><strong>Actionable skills</strong><span>Employer-requested skills with source links.</span></div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def interrupt_payload(result: dict):
    values = result.get("__interrupt__", ())
    return values[0].value if values else None


with st.sidebar:
    st.markdown("## Scout a market")
    st.caption("Describe the role and location. The agent may ask a short clarification question before searching.")
    st.caption("Example: SDE 1 · Bangalore · Entry level")
    with st.form("request"):
        role = st.text_input("Role", placeholder="Software Engineer")
        location = st.text_input("Location", placeholder="Bangalore")
        details = st.text_area("Optional details", placeholder="Entry level, hybrid, salary in INR", height=100)
        busy = st.session_state.research_running or st.session_state.awaiting_interrupt
        submitted = st.form_submit_button(
            "Researching..." if st.session_state.research_running else ("Awaiting your input..." if busy else "Scout the market"),
            type="primary",
            use_container_width=True,
            disabled=busy,
        )
    st.divider()
    st.caption("Provider")
    st.markdown(
        '<div class="provider-badge"><div class="provider-mark">A</div>'
        '<div class="provider-copy"><strong>Adzuna evidence</strong>'
        '<span>Real job postings · source links included</span></div></div>',
        unsafe_allow_html=True,
    )
    st.caption("Results are a provider sample, not a census of the labour market.")

if submitted:
    if not role.strip() or not location.strip():
        st.error("Please enter both a role and a location.")
    else:
        st.session_state.thread_id = str(uuid4())
        st.query_params["thread_id"] = st.session_state.thread_id
        st.session_state.research_running = True
        st.session_state.awaiting_interrupt = False
        st.session_state.pending_request = {
            "request": {"role": role, "location": location, "details": details or None},
            "clarification_rounds": 0,
            "clarification_history": [],
            "batch_analyses": [],
            "analyzed_posting_ids": [],
        }
        st.rerun()

research_finished = False
if st.session_state.get("research_running") and st.session_state.get("pending_request"):
    config = {"configurable": {"thread_id": st.session_state.thread_id}}
    with st.status("Research in progress", expanded=True) as status:
        st.write("Assessing the request and planning the search")
        st.write("Fetching Adzuna postings")
        st.write("Analyzing relevant postings")
        try:
            st.session_state.result = st.session_state.graph.invoke(
                st.session_state.pending_request,
                config,
            )
            status.update(label="Research complete", state="complete", expanded=False)
        except Exception as exc:
            status.update(label="Research failed", state="error", expanded=True)
            message = str(exc)
            if "rate limit" in message.lower() or "quota" in message.lower():
                st.warning("The jobs provider quota or rate limit was reached. Please wait and try again later.")
            else:
                st.error(f"The run could not start: {exc}")
        finally:
            st.session_state.research_running = False
            st.session_state.pending_request = None
            st.session_state.awaiting_interrupt = bool(
                st.session_state.get("result") and interrupt_payload(st.session_state.result)
            )
            research_finished = True

if research_finished:
    st.rerun()

result = st.session_state.get("result")
if result and (payload := interrupt_payload(result)):
    if payload.get("kind") == "search_plan_approval":
        st.info(payload.get("message", "Review the proposed search plan before continuing."))
        st.markdown("#### Proposed search plan")
        st.json(payload.get("search_plan", {}), expanded=True)
        with st.form("search_plan_approval"):
            decision = st.radio("Plan decision", ["Approve plan", "Edit plan"], horizontal=True)
            edited_plan = st.text_area(
                "Edited plan (JSON, optional)",
                value=json.dumps(payload.get("search_plan", {}), indent=2),
                height=180,
                disabled=decision == "Approve plan",
            )
            plan_resume = st.form_submit_button("Continue to job search", type="primary")
        if plan_resume:
            try:
                proposed = SearchPlan.model_validate(json.loads(edited_plan)).model_dump()
            except json.JSONDecodeError as exc:
                st.error(f"The edited plan must be valid JSON: {exc}")
            except ValueError as exc:
                st.error(f"The edited plan is invalid: {exc}")
            else:
                config = {"configurable": {"thread_id": st.session_state.thread_id}}
                try:
                    st.session_state.result = st.session_state.graph.invoke(
                        Command(resume={"approved": decision == "Approve plan", "search_plan": proposed}),
                        config,
                    )
                    st.session_state.awaiting_interrupt = bool(interrupt_payload(st.session_state.result))
                    st.rerun()
                except Exception as exc:
                    st.error(f"The search plan could not be resumed: {exc}")
        st.stop()
    st.info(payload.get("message", "A clarification is needed."))
    with st.form("clarification"):
        answers = {
            question: st.text_input(question, key=f"q-{index}")
            for index, question in enumerate(payload.get("questions", []))
        }
        resume = st.form_submit_button("Continue", type="primary")
    if resume:
        config = {"configurable": {"thread_id": st.session_state.thread_id}}
        with st.spinner("Resuming from the saved checkpoint…"):
            try:
                st.session_state.result = st.session_state.graph.invoke(Command(resume=answers), config)
                st.session_state.awaiting_interrupt = bool(interrupt_payload(st.session_state.result))
                st.rerun()
            except Exception as exc:
                st.error(f"The run could not resume: {exc}")

elif result and result.get("brief"):
    brief = result["brief"]
    notes = brief.get("run_notes", {})
    metrics = [
        ("Relevant postings", notes.get("postings_analysed", "—")),
        ("Postings fetched", notes.get("fetched_postings", "—")),
        ("Fetch attempts", notes.get("fetch_attempts", result.get("fetch_attempts", "—"))),
        ("Evidence sources", len(notes.get("source_urls", []))),
    ]
    st.markdown(
        f'<div class="outlook-card"><div class="outlook-label">Hiring outlook</div>'
        f'<div class="outlook-value">{brief["hiring_outlook"]}</div></div>',
        unsafe_allow_html=True,
    )
    metric_cols = st.columns(4)
    for column, (label, value) in zip(metric_cols, metrics, strict=True):
        with column:
            st.markdown(
                f'<div class="panel"><div class="metric-label">{label}</div>'
                f'<div class="metric-value">{value}</div></div>',
                unsafe_allow_html=True,
            )

    brief_tab, evidence_tab, trace_tab = st.tabs(["Market brief", "Evidence", "Run details"])
    with brief_tab:
        st.markdown(result["brief_markdown"])
    with evidence_tab:
        evidence = notes.get("evidence_postings", []) or result.get("evidence_postings", [])
        if evidence:
            for posting in evidence:
                title = posting.get("title", "Posting")
                company = posting.get("company") or posting.get("organisation") or "Unknown employer"
                url = posting.get("url") or posting.get("redirect_url")
                label = f"{title} — {company}"
                if url:
                    st.markdown(f"- [{label}]({url})")
                else:
                    st.markdown(f"- {label}")
        else:
            st.info("No individual posting evidence was returned for this run.")
    with trace_tab:
        st.json(
            {
                "search_plan": result.get("search_plan"),
                "fetch_attempts": result.get("fetch_attempts"),
                "warnings": result.get("fetch_warnings", []),
            }
        )

    st.markdown("### Export")
    col1, col2 = st.columns(2)
    col1.download_button(
        "Download JSON",
        json.dumps(brief, indent=2),
        "market-brief.json",
        "application/json",
        use_container_width=True,
    )
    col2.download_button(
        "Download Markdown",
        result["brief_markdown"],
        "market-brief.md",
        "text/markdown",
        use_container_width=True,
    )
