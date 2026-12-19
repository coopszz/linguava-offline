import ollama

response = ollama.chat(
    model="gemma3:1b",
    messages=[{"role": "user", "content": "Reply in one short sentence: Why are offline voice assistants helpful for rural areas?"}],
)
print(response["message"]["content"])
