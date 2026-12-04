
import os
import backends
from google import genai

# backends.py automatically loads .env
api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")

client = genai.Client(
    api_key=api_key,
    vertexai=False,
)

models = [
    "gemma-4-31b-it",
    "gemini-3.5-flash-lite",
]

for model in models:
    print(f"\nTesting {model}")
    print("-" * 50)

    try:
        response = client.models.generate_content(
            model=model,
            contents="Which city is the capital of Australia?"
        )

        result = backends.vertex_result(
            response,
            json_native=True
        )

        print("SUCCESS")
        print("Model returned:", result["model_returned"])
        print("Answer:", result["content"])
        print("Finish reason:", result["finish_reason"])
        print("Usage:", result["usage"])

    except Exception as error:
        print("FAILED")
        print(type(error).__name__, str(error))
