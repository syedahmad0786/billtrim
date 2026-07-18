"""AhmadBukhari.com brand kit for Streamlit apps.

Colors, fonts, and layout matched to the live site (AB-website tailwind config):
surface #050505, accents blue #3b82f6 / purple #8b5cf6 / cyan #06b6d4,
gradient 135deg blue->purple->cyan, Inter / Space Grotesk / Playfair Display.
"""
import streamlit as st

SURFACE = "#050505"
SURFACE_100 = "#111111"
SURFACE_200 = "#1a1a1a"
ACCENT_BLUE = "#3b82f6"
ACCENT_PURPLE = "#8b5cf6"
ACCENT_CYAN = "#06b6d4"
GRADIENT = f"linear-gradient(135deg, {ACCENT_BLUE} 0%, {ACCENT_PURPLE} 50%, {ACCENT_CYAN} 100%)"

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Space+Grotesk:wght@400;500;600;700&family=Playfair+Display:wght@600;700&display=swap');

html, body, .stApp {{ background-color: {SURFACE} !important; color: #fff; font-family: 'Inter', system-ui, sans-serif; }}
h1, h2 {{ font-family: 'Space Grotesk', monospace !important; letter-spacing: -0.02em; }}
h3, h4 {{ font-family: 'Inter', sans-serif !important; }}

.ab-hero {{
  font-family: 'Space Grotesk', monospace; font-size: 2.1rem; font-weight: 700; line-height: 1.15;
  background: {GRADIENT}; -webkit-background-clip: text; -webkit-text-fill-color: transparent;
  background-clip: text; margin-bottom: .25rem;
}}
.ab-sub {{ color: rgba(255,255,255,.65); font-size: 1.02rem; margin-bottom: 1.2rem; }}
.ab-chip {{
  display:inline-block; padding: 3px 12px; border-radius: 999px; font-size: .78rem;
  border: 1px solid rgba(139,92,246,.4); color: #c4b5fd; background: rgba(139,92,246,.08);
  margin-right: 6px; margin-bottom: 6px;
}}
.ab-glass {{
  background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.08);
  border-radius: 16px; padding: 1rem 1.2rem; margin-bottom: .8rem;
  box-shadow: 0 8px 32px 0 rgba(0,0,0,.36), inset 0 1px 0 0 rgba(255,255,255,.05);
}}
.ab-metric {{ font-family:'Space Grotesk',monospace; font-size: 1.9rem; font-weight: 700; color: #fff; }}
.ab-metric-label {{ color: rgba(255,255,255,.55); font-size: .8rem; text-transform: uppercase; letter-spacing: .08em; }}
.ab-good {{ color: #34d399; }} .ab-bad {{ color: #f87171; }} .ab-accent {{ color: {ACCENT_PURPLE}; }}
.ab-footer {{
  margin-top: 2.5rem; padding-top: 1rem; border-top: 1px solid rgba(255,255,255,.08);
  color: rgba(255,255,255,.5); font-size: .85rem;
}}
.ab-footer a {{ color: {ACCENT_PURPLE}; text-decoration: none; }}
section[data-testid="stSidebar"] {{ background-color: {SURFACE_100} !important; }}
.stButton>button {{
  background: {GRADIENT}; color: #fff; border: 0; border-radius: 10px; font-weight: 600;
}}
.stButton>button:hover {{ filter: brightness(1.12); color:#fff; }}
[data-testid="stMetricValue"] {{ font-family: 'Space Grotesk', monospace; }}
</style>
"""


def apply_brand(page_title: str, page_icon: str = "⚡"):
    st.set_page_config(page_title=f"{page_title} — Ahmad Bukhari", page_icon=page_icon, layout="wide")
    st.markdown(_CSS, unsafe_allow_html=True)


def hero(title: str, subtitle: str, chips=None):
    st.markdown(f'<div class="ab-hero">{title}</div>', unsafe_allow_html=True)
    st.markdown(f'<div class="ab-sub">{subtitle}</div>', unsafe_allow_html=True)
    if chips:
        st.markdown("".join(f'<span class="ab-chip">{c}</span>' for c in chips), unsafe_allow_html=True)


def footer(tool_name: str):
    st.markdown(
        f'<div class="ab-footer">Built by <a href="https://ahmadbukhari.com" target="_blank">'
        f'Ahmad Bukhari</a> — Agentic AI &amp; Enterprise Automation Architect · '
        f'Founder, AiXCEL Solutions · <a href="https://calendly.com/ahmadbukhari4245" target="_blank">'
        f'Book a call</a> · {tool_name} is part of the '
        f'<a href="https://ahmadbukhari.com/tools" target="_blank">live tools collection</a>.</div>',
        unsafe_allow_html=True,
    )
