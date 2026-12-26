import os
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq

load_dotenv()

def get_supervisor_llm():
    return ChatGoogleGenerativeAI(
        model="gemini-3.5-flash-lite",
        temperature=0.2,
        api_key=os.environ["GOOGLE_API_KEY"],
    )

def get_worker_llm():
    return ChatGroq(
        model="qwen/qwen3.8-27b",
        temperature=0.3,
        api_key=os.environ["GROQ_API_KEY"],
    )