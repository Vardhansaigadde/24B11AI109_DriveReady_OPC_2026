# Day-1: How LLMs work and your first API call

## Task
Create a free API key on Groq and make the first call to a large language model (LLM).

## How LLMs work (in short)
- An LLM is trained on huge amounts of text and learns to **predict the next token** (a word or part of a word).
- Text is split into **tokens**. API usage and free-tier limits are counted in tokens.
- **Temperature** controls randomness: low gives focused, repeatable answers; high gives more creative ones.
- We don't run the model on our laptop. We send text to a provider (**Groq**) over an **API** and get the answer back.

## Step 1 – Create the Groq API key
1. Go to **console.groq.com** and sign up (free, no credit card).
2. Open **API Keys** and click **Create API Key**.
3. Copy the key (it is shown only once).
4. In the repo root, copy `.env.example` to `.env` and paste the key:
   ```
   GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxx
   ```
5. `.env` is in `.gitignore`, so the key is **not** uploaded to the public repo.

## Step 2 – First API call (`task.py`)
1. Loads the key from `.env` with `python-dotenv`.
2. Creates a `ChatGroq` model object with LangChain.
3. Sends one question with `llm.invoke()` and prints the answer.
4. Prints the **tokens used** (input / output / total).
5. Asks the same question at temperature 0 and 1 to show the difference.

## How to run
```bash
pip install -r requirements.txt     # from the repo root
python Day-1/task.py
```

## Sample output
```
Model    : openai/gpt-oss-120b
Question : In 3 short points, explain what a large language model (LLM) is.

Answer:
1. An LLM is an AI model trained on very large amounts of text...
2. It generates text by predicting the next token...
3. It can answer questions, summarise, translate and write code...

Tokens used -> input: 85, output: 120, total: 205

Temperature 0.0: Annapurna Kirana
Temperature 1.0: Godavari Fresh Mart
```
*(Your exact answers will differ.)*

## What I learned
- How to get and safely store an API key (`.env` + `.gitignore`).
- `ChatGroq` + `invoke()` is all you need for a basic LLM call in LangChain.
- Tokens are the "currency" of LLM APIs, and temperature changes how creative the output is.
