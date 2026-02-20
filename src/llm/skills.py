# import sqlite3
# import pandas as pd
# from src.config import DB_PATH

# def extract_skills(text):
#     if pd.isna(text):
#         return ""
#     text_lower = str(text).lower()
#     skills = []
#     for skill in ["python", "sql", "excel", "power bi", "tableau", "aws", "azure", "machine learning"]:
#         if skill in text_lower:
#             skills.append(skill)
#     return ", ".join(skills)

# def run_nlp_skill_extraction():
#     conn = sqlite3.connect(DB_PATH)

#     # Load job descriptions (no id in table, so we create one)
#     df = pd.read_sql("SELECT description FROM jobs", conn)
#     df = df.reset_index().rename(columns={"index": "id"})  # synthetic ID

#     # Extract skills
#     df["skills"] = df["description"].apply(extract_skills)

#     # Save into job_skills_nlp
#     df[["id", "skills"]].to_sql("job_skills_nlp", conn, if_exists="replace", index=False)

#     conn.close()
#     print("✅ NLP skills extracted and saved to job_skills_nlp")

# if __name__ == "__main__":
#     run_nlp_skill_extraction()
# src/llm_skills/skills.py
# src/llm_skills/skills.py
import os
import json
import sqlite3
import pandas as pd
from dotenv import load_dotenv
from src.config import DB_PATH

load_dotenv()  # load .env keys

# -------------------------
# CONFIGURATION
# -------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "openai").lower()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

# -------------------------
# OPENAI SETUP
# -------------------------
try:
    import openai
    openai.api_key = OPENAI_API_KEY
except ImportError:
    openai = None

def extract_skills_openai(text: str) -> str:
    if pd.isna(text):
        return ""
    prompt = f"""
Extract only technical skills (languages, tools, frameworks, cloud platforms, ML libraries)
from the following job description. Return a JSON array of skills only.

Job Description: {text}
"""
    try:
        response = openai.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0
        )
        skills_text = response.choices[0].message.content
        try:
            skills_list = json.loads(skills_text)
            return ", ".join(skills_list) if isinstance(skills_list, list) else ""
        except json.JSONDecodeError:
            print(f"⚠️ OpenAI returned non-JSON output: {skills_text}")
            return ""
    except Exception as e:
        print(f"⚠️ OpenAI extraction failed: {e}")
        return ""

# -------------------------
# GEMINI SETUP
# -------------------------
_GLOBAL_CLIENT = None
try:
    from google import genai # pip install google-genai
    if GEMINI_API_KEY:
        _GLOBAL_CLIENT = genai.Client(api_key=GEMINI_API_KEY)
except ImportError:
    genai = None

def _strip_markdown(s: str) -> str:
    s = s.strip()
    if s.startswith("```json"):
        s = s[len("```json"):].strip()
    if s.startswith("```"):
        s = s[len("```"):].strip()
    if s.endswith("```"):
        s = s[:-len("```")].strip()
    return s

def extract_skills_gemini(text: str, model: str = "gemini-2.5-flash") -> str:
    if pd.isna(text):
        return ""
    if genai is None or (_GLOBAL_CLIENT is None and not GEMINI_API_KEY):
        print("⚠️ Gemini client not available or API key missing")
        return ""
    client = _GLOBAL_CLIENT if _GLOBAL_CLIENT else genai.Client(api_key=GEMINI_API_KEY)
    prompt = f"Extract technical skills from this job description. Return JSON array only:\n{text}"
    try:
        response = client.models.generate_content(
            model=model,
            contents=[{"parts": [{"text": prompt}]}]
        )
        raw_output = _strip_markdown(response.text)
        try:
            skills_list = json.loads(raw_output)
            return ", ".join(skills_list) if isinstance(skills_list, list) else ""
        except json.JSONDecodeError:
            print(f"⚠️ Gemini returned non-JSON output: {raw_output}")
            return ""
    except Exception as e:
        print(f"⚠️ Gemini extraction failed: {e}")
        return ""

# -------------------------
# WRAPPER FUNCTION
# -------------------------
def extract_skills(text: str) -> str:
    if LLM_PROVIDER == "openai":
        if not openai:
            raise ImportError("OpenAI library not installed")
        return extract_skills_openai(text)
    elif LLM_PROVIDER == "gemini":
        return extract_skills_gemini(text)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER: {LLM_PROVIDER}")

# -------------------------
# RUN EXTRACTION ON DB
# -------------------------
def run_llm_skill_extraction():
    """Read jobs from DB, extract skills, save results"""
    conn = sqlite3.connect(DB_PATH)
    df = pd.read_sql("SELECT description FROM jobs", conn)
    df = df.reset_index().rename(columns={"index": "id"})  # synthetic ID
    print(f"🚀 Extracting skills using {LLM_PROVIDER.upper()}...")
    df["skills"] = df["description"].apply(extract_skills)
    df[["id", "skills"]].to_sql("job_skills_nlp", conn, if_exists="replace", index=False)
    conn.close()
    print(f"✅ Skills extracted and saved to job_skills_nlp using {LLM_PROVIDER.upper()}")

if __name__ == "__main__":
    run_llm_skill_extraction()