import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise ValueError("GEMINI_API_KEY is not set in the environment.")

llm = ChatGoogleGenerativeAI(
    model="gemini-3.5-flash",
    temperature=0,
)

try:
    response = llm.invoke("Hello! Give me a short 10-word introduction.")
    print("Connection successful. Response:")
    print(response.content)
except Exception as e:
    print(f"Connection failed: {e}")