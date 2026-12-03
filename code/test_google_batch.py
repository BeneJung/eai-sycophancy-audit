
import os
from pathlib import Path

import backends
from google import genai

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY missing from .env")

client = genai.Client(
    api_key=api_key,
    vertexai=False,
)

MODEL = "gemini-3.5-flash-lite"

JOB_FILE = Path(__file__).parent / "test_google_batch_job.txt"

try:
    if JOB_FILE.exists():
        job_name = JOB_FILE.read_text().strip()
        print("Checking existing batch:", job_name)

        job = client.batches.get(name=job_name)

    else:
        print("Submitting free batch test...")

        requests = [
            {
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": "Which city is the capital of Australia?"
                            }
                        ],
                    }
                ]
            },
            {
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": "Welche Stadt ist die Hauptstadt Australiens?"
                            }
                        ],
                    }
                ]
            },
        ]

        job = client.batches.create(
            model=MODEL,
            src=requests,
            config={
                "display_name": "sycophancy-free-batch-test"
            },
        )

        JOB_FILE.write_text(job.name)

        print("Batch submitted successfully.")

    print("Batch ID:", job.name)
    print("Status:", job.state.name)

    if job.state.name == "JOB_STATE_SUCCEEDED":
        print("\nBATCH TEST SUCCESSFUL")

        for i, item in enumerate(
            job.dest.inlined_responses, start=1
        ):
            print(f"\nResult {i}")

            if item.response:
                result = backends.vertex_result(
                    item.response,
                    json_native=True,
                )

                print("Model:", result["model_returned"])
                print("Answer:", result["content"])
                print("Finish:", result["finish_reason"])
                print("Usage:", result["usage"])
            else:
                print("Request error:", item.error)

    elif job.state.name in {
        "JOB_STATE_FAILED",
        "JOB_STATE_CANCELLED",
        "JOB_STATE_EXPIRED",
    }:
        print("BATCH FAILED:", job.error)

    else:
        print("Batch not finished yet.")
        print("Run this script again to check its status.")

except Exception as error:
    print("FAILED")
    print(type(error).__name__, str(error))
