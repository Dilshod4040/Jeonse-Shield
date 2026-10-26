"""Check that your .env keys work.  Run:  python scripts/check_setup.py"""
import os
import sys

from dotenv import load_dotenv

load_dotenv()

if os.getenv("ANTHROPIC_API_KEY"):
    from langchain_anthropic import ChatAnthropic
    llm = ChatAnthropic(model=os.getenv("LLM_MODEL") or "claude-haiku-5-5")
elif os.getenv("OPENAI_API_KEY"):
    from langchain_openai import ChatOpenAI
    llm = ChatOpenAI(model=os.getenv("LLM_MODEL") or "gpt-4o-mini")
else:
    sys.exit("No ANTHROPIC_API_KEY or OPENAI_API_KEY found in .env")

answer = llm.invoke("Explain the Korean term 근저당 in one simple sentence in Uzbek.")
print("LLM OK ->", answer.content)

for key in ["DATA_GO_KR_API_KEY", "KAKAO_REST_API_KEY", "LANGSMITH_API_KEY"]:
    print(f"{key}: {'set' if os.getenv(key) else 'missing (needed later)'}")
