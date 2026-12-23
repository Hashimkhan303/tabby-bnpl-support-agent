import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file when running locally

MODEL_NAME = "openai/gpt-oss-120b"
MAX_TOKENS = 500
SUPPORT_EMAIL = "help@tabby.ai"

# Reliability settings (can be changed without editing code)
REQUEST_TIMEOUT_SECONDS = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "20"))
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "2"))


def get_api_key():
    return os.getenv("GROQ_API_KEY")