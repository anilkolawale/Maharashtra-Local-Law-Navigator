from core.use_cases import SpeechRecognizerClient
from google.genai import types

class GeminiSpeechRecognizer(SpeechRecognizerClient):
    def __init__(self, llm_client):
        self.llm_client = llm_client

    def transcribe(self, audio_bytes: bytes, language_code: str, mime_type: str = "audio/webm") -> str:
        # Determine transcription instruction prompt based on language
        if language_code.startswith("mr"):
            prompt = "या ऑडिओचे मराठीत अचूक लिप्यंतरण (transcribe) करा. केवळ ऑडिओमधील बोललेले शब्दच लिहा, दुसरे काहीही लिहू नका."
        elif language_code.startswith("hi"):
            prompt = "इस ऑडियो का हिंदी में सटीक प्रतिलेखन (transcription) करें। केवल वही लिखें जो ऑडियो में बोला गया है, अन्य कुछ नहीं।"
        else:
            prompt = "Transcribe the following audio exactly. Output only the spoken words, nothing else."

        try:
            client = self.llm_client.client
            response = client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[
                    types.Part.from_bytes(
                        data=audio_bytes,
                        mime_type=mime_type
                    ),
                    prompt
                ]
            )
            text = response.text
            if text:
                return text.strip()
            return ""
        except Exception as e:
            print(f"[GeminiSpeechRecognizer] Error during transcription: {e}")
            raise e
