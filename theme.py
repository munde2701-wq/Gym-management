"""Responsive gym theme and vector hero banner for the Streamlit app."""
import base64
import pathlib
import streamlit as st

ASSETS = pathlib.Path(__file__).parent / "assets"

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;600&display=swap');
html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
h1, h2, h3 { font-family: 'Bebas Neue', Impact, sans-serif !important; letter-spacing: 2px; text-transform: uppercase; }
h1 { font-size: 3rem !important; }
h1 span.accent, h2 span.accent { color: #FF4D1A; }

.stApp { background: radial-gradient(circle at 15% 0%, #1c0d08 0%, #0B0B0D 45%); }
section[data-testid="stSidebar"] { background: #101013; border-right: 3px solid #FF4D1A; }
div[data-testid="stMainBlockContainer"] { max-width: 1440px; padding-top: 2rem; }

.hero { width: 100%; height: clamp(170px, 22vw, 300px); border-radius: 14px; overflow: hidden; margin-bottom: 1.2rem;
        box-shadow: 0 8px 30px rgba(255,77,26,.2); border: 1px solid #2a2a30; }
.hero img { width: 100%; height: 100%; object-fit: cover; }

div[data-testid="stMetric"] { background: linear-gradient(145deg, #1b1b20, #121215); border: 1px solid #2a2a30;
        border-left: 5px solid #FF4D1A; padding: 14px 16px; border-radius: 12px; }
div[data-testid="stMetricValue"] { font-family: 'Bebas Neue', sans-serif; font-size: 2.4rem; color: #FF4D1A; }
div[data-testid="stMetricLabel"] { text-transform: uppercase; letter-spacing: 1px; color: #b5b5bc; }

.stButton > button, .stDownloadButton > button, div[data-testid="stFormSubmitButton"] > button {
  background: linear-gradient(90deg, #FF4D1A, #ff7a1a); color: #fff; border: 0; border-radius: 8px;
  font-weight: 700; text-transform: uppercase; letter-spacing: 1px; transition: transform .15s, box-shadow .15s; }
.stButton > button:hover, .stDownloadButton > button:hover, div[data-testid="stFormSubmitButton"] > button:hover {
  transform: translateY(-2px); box-shadow: 0 6px 18px rgba(255,77,26,.45); color: #fff; }

button[data-baseweb="tab"][aria-selected="true"] { color: #FF4D1A !important; }
div[data-baseweb="tab-highlight"] { background-color: #FF4D1A !important; }
div[data-testid="stDataFrame"] { border: 1px solid #2a2a30; border-radius: 10px; }

@media (max-width: 760px) {
  div[data-testid="stMainBlockContainer"] { padding: 1rem 1rem 2rem; }
  h1 { font-size: 2.25rem !important; }
  h2 { font-size: 1.75rem !important; }
  .hero { height: clamp(145px, 38vw, 220px); }
  .hero img { object-position: left center; }
  div[data-testid="stHorizontalBlock"] { flex-wrap: wrap; gap: .75rem; }
  div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    flex: 1 1 calc(50% - .75rem) !important;
    min-width: calc(50% - .75rem) !important;
  }
  .st-key-login_layout div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:first-child,
  .st-key-login_layout div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:last-child {
    display: none;
  }
  .st-key-login_layout div[data-testid="stHorizontalBlock"] > div[data-testid="column"] {
    flex: 1 1 100% !important;
    min-width: 100% !important;
  }
  div[data-testid="stMetric"] { padding: 12px; }
  div[data-testid="stMetricValue"] { font-size: 1.8rem; }
  [data-testid="stDataFrame"] { max-width: 100%; overflow-x: auto; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { scroll-behavior: auto !important; transition-duration: .01ms !important; }
}
</style>
"""


def apply_theme():
    st.markdown(CSS, unsafe_allow_html=True)


def hero():
    svg = (ASSETS / "hero.svg").read_bytes()
    b64 = base64.b64encode(svg).decode()
    st.markdown(f'<div class="hero"><img src="data:image/svg+xml;base64,{b64}"/></div>',
                unsafe_allow_html=True)
