import os
from dotenv import load_dotenv

load_dotenv()

# File paths
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "output.xlsx")
OUTPUT_SHEET = "results"
EXPECTED_FILE = os.path.join(os.path.dirname(__file__), "expected.xlsx")
EXPECTED_SHEET = "BM Ques (Single turn)"
REPORT_FILE = os.path.join(os.path.dirname(__file__), "evaluation_report.xlsx")

# V2 file paths
OUTPUT_V2_FILE = os.path.join(os.path.dirname(__file__), "output_new_format.xlsx")
REPORT_V2_FILE = os.path.join(os.path.dirname(__file__), "evaluation_report_v2.xlsx")

# V3 file paths (output_2 + bitu_silver_sql)
OUTPUT_V3_FILE = os.path.join(os.path.dirname(__file__), "output_2.xlsx")
EXPECTED_V3_FILE = os.path.join(os.path.dirname(__file__), "bitu_silver_sql.xlsx")
REPORT_V3_FILE = os.path.join(os.path.dirname(__file__), "evaluation_report_v3.xlsx")

# LLM settings
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL")
OPENAI_MODEL = os.getenv("OPENAI_MODEL")
