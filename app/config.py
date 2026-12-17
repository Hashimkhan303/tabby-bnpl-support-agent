import os
from dotenv import load_dotenv

load_dotenv()  # reads the .env file when running locally

MODEL_NAME = "openai/gpt-oss-120b"
MAX_TOKENS = 500
SUPPORT_EMAIL = "help@tabby.ai"


def get_api_key():
    return os.getenv("GROQ_API_KEY")