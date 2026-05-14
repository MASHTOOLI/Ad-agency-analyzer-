import streamlit as st

def inject_custom_css(is_dark=True):
    # Base Theme Variables
    if is_dark:
        bg_gradient = "linear-gradient(135deg, #09090b 0%, #18181b 100%)"
        card_bg = "rgba(39, 39, 42, 0.4)"
        card_border = "rgba(255, 255, 255, 0.05)"
        card_hover_border = "rgba(139, 92, 246, 0.4)"
        text_primary = "#f8fafc"
        text_secondary = "#a1a1aa"
        accent_gradient = "linear-gradient(135deg, #8b5cf6 0%, #6366f1 100%)"
        accent_hover = "linear-gradient(135deg, #a78bfa 0%, #818cf8 100%)"
        shadow_base = "0 8px 32px 0 rgba(0, 0, 0, 0.3)"
        shadow_hover = "0 12px 40px 0 rgba(139, 92, 246, 0.25)"
    else:
        bg_gradient = "linear-gradient(135deg, #f8fafc 0%, #e2e8f0 100%)"
        card_bg = "rgba(255, 255, 255, 0.6)"
        card_border = "rgba(0, 0, 0, 0.05)"
        card_hover_border = "rgba(99, 102, 241, 0.4)"
        text_primary = "#0f172a"
        text_secondary = "#475569"
        accent_gradient = "linear-gradient(135deg, #6366f1 0%, #4f46e5 100%)"
        accent_hover = "linear-gradient(135deg, #818cf8 0%, #6366f1 100%)"
        shadow_base = "0 8px 32px 0 rgba(30, 41, 59, 0.08)"
        shadow_hover = "0 12px 40px 0 rgba(99, 102, 241, 0.2)"

    css = f"""
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@300;400;500;600;700;800&display=swap');

    /* Global Typography & Background */
    html, body, [class*="css"] {{
        font-family: 'Plus Jakarta Sans', sans-serif !important;
        color: {text_primary} !important;
    }}

    /* App Background */
    .stApp {{
        background: {bg_gradient} !important;
        background-attachment: fixed !important;
    }}

    /* Headers */
    h1, h2, h3 {{
        font-weight: 800 !important;
        letter-spacing: -0.02em !important;
        background: {accent_gradient};
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        margin-bottom: 1rem !important;
    }}

    h4, h5, h6 {{
        font-weight: 700 !important;
        color: {text_primary} !important;
    }}

    p, span, div {{
        color: {text_primary};
    }}

    .stMarkdown p {{
        color: {text_secondary} !important;
        font-weight: 400 !important;
    }}

    /* Containers and Cards (Glassmorphism) */
    div[data-testid="stVerticalBlock"] > div[style*="flex-direction: column;"] > div[data-testid="stVerticalBlock"], 
    .stForm, div[data-testid="stExpander"] {{
        background: {card_bg} !important;
        backdrop-filter: blur(16px) !important;
        -webkit-backdrop-filter: blur(16px) !important;
        border: 1px solid {card_border} !important;
        border-radius: 24px !important;
        padding: 1.5rem !important;
        box-shadow: {shadow_base} !important;
        transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }}
    
    div[data-testid="stVerticalBlock"] > div[style*="flex-direction: column;"] > div[data-testid="stVerticalBlock"]:hover,
    .stForm:hover {{
        transform: translateY(-4px) scale(1.005) !important;
        border-color: {card_hover_border} !important;
        box-shadow: {shadow_hover} !important;
    }}

    /* Buttons */
    button[data-testid="baseButton-primary"] {{
        background: {accent_gradient} !important;
        border: none !important;
        border-radius: 14px !important;
        font-weight: 600 !important;
        color: #ffffff !important;
        padding: 0.5rem 1.5rem !important;
        box-shadow: 0 4px 15px rgba(99, 102, 241, 0.3) !important;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1) !important;
    }}

    button[data-testid="baseButton-primary"]:hover {{
        background: {accent_hover} !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 8px 25px rgba(99, 102, 241, 0.5) !important;
    }}
    
    button[data-testid="baseButton-primary"]:active {{
        transform: translateY(1px) !important;
        box-shadow: 0 2px 10px rgba(99, 102, 241, 0.3) !important;
    }}

    button[data-testid="baseButton-secondary"] {{
        background: {card_bg} !important;
        border: 1px solid {card_border} !important;
        border-radius: 14px !important;
        font-weight: 600 !important;
        color: {text_primary} !important;
        backdrop-filter: blur(8px) !important;
        transition: all 0.3s ease !important;
    }}

    button[data-testid="baseButton-secondary"]:hover {{
        border-color: {card_hover_border} !important;
        background: rgba(139, 92, 246, 0.1) !important;
        transform: translateY(-2px) !important;
        box-shadow: 0 4px 20px rgba(139, 92, 246, 0.15) !important;
    }}

    /* Inputs, Textareas, Selectboxes */
    .stTextInput > div > div > input,
    .stSelectbox > div > div > div,
    .stNumberInput > div > div > input {{
        background: {card_bg} !important;
        border-radius: 12px !important;
        border: 1px solid {card_border} !important;
        color: {text_primary} !important;
        padding: 0.5rem 1rem !important;
        transition: all 0.3s ease !important;
    }}
    
    .stTextInput > div > div > input:focus,
    .stSelectbox > div > div > div:focus,
    .stNumberInput > div > div > input:focus {{
        border-color: #8b5cf6 !important;
        box-shadow: 0 0 0 3px rgba(139, 92, 246, 0.2) !important;
        background: rgba(255, 255, 255, 0.05) !important;
    }}

    /* Metrics (KPIs) */
    [data-testid="stMetric"] {{
        background: {card_bg} !important;
        backdrop-filter: blur(12px) !important;
        border: 1px solid {card_border} !important;
        border-radius: 20px !important;
        padding: 1.5rem !important;
        text-align: center !important;
        box-shadow: {shadow_base} !important;
        transition: all 0.4s ease !important;
    }}
    
    [data-testid="stMetric"]:hover {{
        transform: translateY(-6px) scale(1.02) !important;
        border-color: {card_hover_border} !important;
        box-shadow: {shadow_hover} !important;
    }}
    
    [data-testid="stMetricValue"] {{
        font-size: 2.8rem !important;
        font-weight: 800 !important;
        background: {accent_gradient};
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}

    [data-testid="stMetricLabel"] {{
        font-size: 1rem !important;
        font-weight: 600 !important;
        color: {text_secondary} !important;
        text-transform: uppercase;
        letter-spacing: 1px;
    }}

    /* Dataframes and Tables */
    .stDataFrame, [data-testid="stTable"] {{
        border-radius: 16px !important;
        overflow: hidden !important;
        border: 1px solid {card_border} !important;
        box-shadow: {shadow_base} !important;
    }}

    /* Sidebar styling */
    [data-testid="stSidebar"] {{
        background: {card_bg} !important;
        backdrop-filter: blur(20px) !important;
        border-right: 1px solid {card_border} !important;
    }}

    /* Tabs */
    .stTabs [data-baseweb="tab-list"] {{
        gap: 10px;
        background-color: transparent;
    }}
    
    .stTabs [data-baseweb="tab"] {{
        background: {card_bg} !important;
        border-radius: 10px 10px 0 0 !important;
        border: 1px solid {card_border} !important;
        border-bottom: none !important;
        padding: 10px 20px !important;
        font-weight: 600 !important;
        color: {text_secondary} !important;
        transition: all 0.3s ease;
    }}
    
    .stTabs [aria-selected="true"] {{
        background: {accent_gradient} !important;
        color: #fff !important;
        border-color: transparent !important;
    }}

    /* Top padding removal */
    .block-container {{
        padding-top: 2rem !important;
        max-width: 1400px !important;
    }}

    /* Feature Cards (Used in Intelligence and Competitor dashboards) */
    .feature-card {{
        background: {card_bg};
        padding: 20px;
        border-radius: 15px;
        border-right: 4px solid #8b5cf6;
        margin-bottom: 15px;
        box-shadow: {shadow_base};
        transition: all 0.3s ease;
    }}
    .feature-card:hover {{
        transform: translateY(-4px);
        box-shadow: {shadow_hover};
    }}
    .feature-card h4 {{
        color: #8b5cf6 !important;
        margin-bottom: 8px;
        font-weight: 800 !important;
    }}
    
    /* Main Headers */
    .main-header {{
        font-size: 38px;
        font-weight: 800;
        text-align: center;
        text-shadow: 0 0 15px rgba(139, 92, 246, 0.5);
        margin-bottom: 30px;
        background: {accent_gradient};
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }}
    </style>
    """
    st.markdown(css, unsafe_allow_html=True)
