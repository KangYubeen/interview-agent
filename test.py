import os
from dotenv import load_dotenv
from google import genai

load_dotenv()
client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

res = client.models.generate_content(
    model="gemini-3.5-flash-lite",
    contents="안녕",
)
print(res.text)