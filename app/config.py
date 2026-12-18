import os
from pathlib import Path
from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent.parent #Корневая папка проекта
load_dotenv(BASE_DIR / ".env")

DATABASE_URL = os.getenv("DATABASE_URL")
SECRET_KEY = os.getenv("SECRET_KEY")
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").lower()
COOKIE_SECURE = ENVIRONMENT == "production" #True or False

SESSION_COOKIE_NAME = "gazyava_session"
SESSION_LIFETIME_DAYS = 7
SESSION_MAX_AGE = SESSION_LIFETIME_DAYS * 24 * 60 * 60   #SESSION_LIFETIME_DAYS в секундах
