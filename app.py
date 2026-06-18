import streamlit as st
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(BASE_DIR, "backend"))

from llm_extract import run_pipeline
from datetime import datetime

# ---------------- UI CONFIG ---------------- #
st.set_page_config(page_title="Voter PDF AI Extractor", layout="centered")

st.markdown(
    """
    <style>

    /* Entire app background */
    .stApp {
        background-color: #fff3b0 !important;
    }

    /* Main block container */
    .block-container {
        background-color: #fff3b0 !important;
    }

    /* Top header */
    header[data-testid="stHeader"] {
        background-color: #fff3b0 !important;
    }

    /* Toolbar */
    div[data-testid="stToolbar"] {
        background-color: #fff3b0 !important;
    }

    /* Sidebar */
    section[data-testid="stSidebar"] {
        background-color: #fff3b0 !important;
    }

    /* File uploader box */
    .stFileUploader {
        background-color: #fff3b0 !important;
    }

    /* ALL text dark and bold */
    h1, h2, h3, h4, h5, h6 {
        color: #1a1a1a !important;
        font-weight: 800 !important;
        white-space: nowrap !important;
        font-size: clamp(1rem, 2.5vw, 2rem) !important;
    }

    p, span, div, label, .stWrite, .stMarkdown {
        color: #1a1a1a !important;
        font-weight: 700 !important;
    }

    /* File uploader label */
    .stFileUploader label {
        color: #1a1a1a !important;
        font-weight: 700 !important;
    }

    /* Button text */
    .stButton > button {
        color: #1a1a1a !important;
        font-weight: 700 !important;
        border: 2px solid #1a1a1a !important;
    }

    /* Spinner text */
    .stSpinner p {
        color: #1a1a1a !important;
        font-weight: 700 !important;
    }

    /* Success message — deeper green */
    .stAlert[data-baseweb="notification"] {
        background-color: #1a7a1a !important;
        border: 2px solid #145214 !important;
    }

    div[data-testid="stNotification"] {
        background-color: #1a7a1a !important;
    }

    /* Success text white for contrast on dark green */
    .stSuccess, [data-testid="stNotification"] p {
        color: #ffffff !important;
        font-weight: 700 !important;
    }

    </style>
    """,
    unsafe_allow_html=True
)

st.markdown("<h1>📄 AI-Powered Voter Data Extraction</h1>", unsafe_allow_html=True)
st.write("Upload a voter list and get structured Excel output using AI")

# ---------------- FILE UPLOAD ---------------- #
uploaded_file = st.file_uploader("Upload PDF", type=["pdf"])

# ---------------- PROCESS BUTTON ---------------- #
if uploaded_file is not None:

    os.makedirs("../input_pdfs", exist_ok=True)
    input_path = f"../input_pdfs/{uploaded_file.name}"

    with open(input_path, "wb") as f:
        f.write(uploaded_file.read())

    st.success("File uploaded successfully!")

    if st.button("🚀 Process PDF"):

        with st.spinner("Processing... please wait ⏳"):

            try:
                output = run_pipeline(input_path)

                st.success("Processing completed!")

                st.write("### 📊 Summary")
                st.write(f"Total records extracted: {len(output['records'])}")

                excel_path = output["excel_path"]
                with open(excel_path, "rb") as f:
                    st.download_button(
                        label="⬇ Download Excel",
                        data=f,
                        file_name=os.path.basename(excel_path),
                        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    )

                json_path = output["json_path"]
                with open(json_path, "rb") as f:
                    st.download_button(
                        label="⬇ Download JSON",
                        data=f,
                        file_name=os.path.basename(json_path),
                        mime="application/json"
                    )

            except Exception as e:
                st.error(f"Error: {e}")


