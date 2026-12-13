import os
import time
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
MODEL = "gemini-3.5-flash-lite"

def ask_llm(system, user, max_tokens=1500):
    last_err = None
    for attempt in range(5):  # 503/429 등 일시 오류 시 최대 5번 재시도
        try:
            res = client.models.generate_content(
                model=MODEL,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    max_output_tokens=max_tokens,
                ),
            )
            return (res.text or "").strip()
        except Exception as e:
            last_err = e
            msg = str(e)
            if "503" in msg or "429" in msg or "UNAVAILABLE" in msg:
                time.sleep(2 * (attempt + 1))  # 2, 4, 6, 8초 대기 후 재시도
                continue
            raise
    raise last_err