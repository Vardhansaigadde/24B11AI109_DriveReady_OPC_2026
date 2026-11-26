"""
Day-1: How LLMs work and your first API call
Task: Create a Groq API key and make the first LLM call using LangChain.
"""

import os
import sys

from dotenv import load_dotenv
from langchain_groq import ChatGroq

# 1. Load the API key from the .env file (never hard-code keys in a public repo)
load_dotenv()

if not os.getenv("GROQ_API_KEY"):
    sys.exit("GROQ_API_KEY not found. Copy .env.example to .env and add your key.")

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

# 2. Create the LLM object.
#    temperature = randomness: 0 gives focused answers, 1 gives more creative ones.
llm = ChatGroq(model=MODEL, temperature=0.3)

# 3. First API call: send one question, get one answer
question = "In 3 short points, explain what a large language model (LLM) is."
print(f"Model    : {MODEL}")
print(f"Question : {question}\n")

response = llm.invoke(question)
print("Answer:")
print(response.content)

# 4. Every call uses tokens. Free tiers are limited by tokens, so it's good to watch them.
usage = response.usage_metadata or {}
print("\nTokens used ->",
      f"input: {usage.get('input_tokens')},",
      f"output: {usage.get('output_tokens')},",
      f"total: {usage.get('total_tokens')}")

# 5. Same question at two temperatures, to see how it changes the answer
prompt = "Suggest a catchy name for a kirana (grocery) store in Andhra Pradesh. Reply with only the name."
for temp in (0.0, 1.0):
    answer = ChatGroq(model=MODEL, temperature=temp).invoke(prompt).content.strip()
    print(f"\nTemperature {temp}: {answer}")
