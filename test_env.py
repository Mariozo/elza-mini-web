from dotenv import load_dotenv
import os

# Ielādē .env failu
load_dotenv(dotenv_path="E:/Burtnieks/Elza_Agent/.env")

# Pārbaudi atslēgu
print("ATSLEGA:", os.getenv("OPENAI_API_KEY"))
