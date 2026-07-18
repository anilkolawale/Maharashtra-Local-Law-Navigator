import os
from google import genai
from core.use_cases import LLMClient

class GeminiLLMClient(LLMClient):
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self._client = None

    @property
    def client(self):
        if self._client is None:
            if not self.api_key:
                raise ValueError("GEMINI_API_KEY not found in environment variables.")
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def generate_content(self, prompt: str) -> str:
        try:
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=prompt,
            )
            # Check for safety filter blocks
            if response.candidates and response.candidates[0].finish_reason == 'SAFETY':
                return "Response blocked by AI safety filters. Please rephrase."
            return response.text
        except Exception as e:
            print(f"[GeminiLLMClient] Error: {e}")
            return None
