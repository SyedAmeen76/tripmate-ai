import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "").strip()
    groq_model: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
    aviationstack_api_key: str = os.getenv("AVIATIONSTACK_API_KEY", "").strip()
    tavily_api_key: str = os.getenv("TAVILY_API_KEY", "").strip()
    database_url: str = os.getenv("DATABASE_URL", "").strip()


settings = Settings()