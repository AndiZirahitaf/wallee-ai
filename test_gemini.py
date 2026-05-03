from google import genai

client = genai.Client(api_key="AIzaSyDEUBs2fYRgtDVoM0D0n5pXzC7rB0o9khk")

response = client.models.generate_content(
    model="gemini-2.0-flash-lite",
    contents="Halo, kamu siapa?"
)

print(response.text)