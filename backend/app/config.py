from pathlib import Path
import os

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
ARTIFACT_DIR = BASE_DIR / "artifacts"
DB_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'intellilearn.db'}")
SECRET_KEY = os.getenv("SECRET_KEY", "CHANGE_THIS_DEMO_SECRET_BEFORE_DEPLOYMENT")
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "720"))
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
