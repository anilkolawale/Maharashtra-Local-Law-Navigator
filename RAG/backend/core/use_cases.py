from abc import ABC, abstractmethod
from typing import List, Optional, Dict
from core.entities import LawRecord, SearchResult

# --- Domain Service Interfaces ---

class LLMClient(ABC):
    @abstractmethod
    def generate_content(self, prompt: str) -> Optional[str]:
        pass


class VectorStore(ABC):
    @abstractmethod
    def search(self, query: str, k: int) -> List[Dict]:
        """Searches vector index and returns list of dicts with 'record_id' and 'score'."""
        pass

    @abstractmethod
    def rebuild_index(self, records: List[LawRecord]) -> None:
        pass


class SpeechRecognizerClient(ABC):
    @abstractmethod
    def transcribe(self, audio_bytes: bytes, language_code: str, mime_type: str = "audio/webm") -> str:
        pass


class LawRepository(ABC):
    @abstractmethod
    def get_by_id(self, law_id: int) -> Optional[LawRecord]:
        pass

    @abstractmethod
    def get_all(self) -> List[LawRecord]:
        pass

    @abstractmethod
    def add(self, category: str, title: str, description: str, applicable_act: str, penalty: str, authority: str, jurisdiction: str) -> LawRecord:
        pass

    @abstractmethod
    def update(self, record_id: int, category: str, title: str, description: str, applicable_act: str, penalty: str, authority: str, jurisdiction: str) -> bool:
        pass

    @abstractmethod
    def delete(self, record_id: int) -> bool:
        pass



# --- Business Use Cases ---

class SearchLawsUseCase:
    def __init__(self, vector_store: VectorStore, law_repository: LawRepository):
        self.vector_store = vector_store
        self.law_repository = law_repository

    def execute(self, query: str, k: int, jurisdiction_filter: str = "All") -> List[SearchResult]:
        # Fetch larger pool from vector store to account for filtering
        pool_k = k * 3 if jurisdiction_filter != "All" else k
        vector_results = self.vector_store.search(query, k=pool_k)

        filtered: List[SearchResult] = []
        filter_term = jurisdiction_filter.lower()

        for v_res in vector_results:
            record_id = v_res.get("record_id")
            score = v_res.get("score", 0.0)

            # Resolve full entity record from SQLite database
            record = self.law_repository.get_by_id(record_id)
            if not record:
                continue

            if jurisdiction_filter == "All":
                filtered.append(SearchResult(record=record, score=score))
                if len(filtered) == k:
                    break
            else:
                rec_juris = record.jurisdiction.lower()
                # State-wide laws apply to all districts
                if filter_term in rec_juris or "maharashtra" in rec_juris:
                    filtered.append(SearchResult(record=record, score=score))
                    if len(filtered) == k:
                        break

        return filtered


class GenerateLegalAnswerUseCase:
    def __init__(self, llm_client: LLMClient, search_laws_use_case: SearchLawsUseCase):
        self.llm_client = llm_client
        self.search_laws_use_case = search_laws_use_case

    def execute(self, query: str, k: int, user_lang: str, jurisdiction_filter: str = "All") -> Dict:
        query_en = query
        # Translate to English for search queries if query is non-English
        if user_lang != "en":
            translation_prompt = f"Translate the following text from {user_lang} to en. Only return the translated text, nothing else.\n\nText: {query}"
            translated = self.llm_client.generate_content(translation_prompt)
            if translated:
                query_en = translated.strip()

        # Run Search Laws use case
        search_results = self.search_laws_use_case.execute(query_en, k=k, jurisdiction_filter=jurisdiction_filter)

        # Build context
        context_blocks = [s_res.record.to_searchable_string() for s_res in search_results]
        context = "\n\n".join(context_blocks)

        # Resolve target language name
        lang_names = {
            "en": "English",
            "hi": "Hindi",
            "mr": "Marathi"
        }
        target_lang_name = lang_names.get(user_lang, "English")

        # Generate RAG answer
        prompt = f"""
        You are a legal assistant specializing in Maharashtra local laws and Indian law.

        Strict Grounding and Referencing Rules:
        1. Your answer must be 100% based on and supported by the "Context from local records" provided below.
        2. Do NOT use external legal assumptions or rules that are not explicitly mentioned in the context.
        3. You MUST explicitly list the legal government rules, including the Applicable Act/Section, Authority, and Penalty, in a clear "References / संदर्भ" section at the end of your response.
        4. If the provided context does not contain enough information to answer the question, state exactly:
           - In English: "Relevant official government rules for this question were not found in the database."
           - In Hindi: "इस प्रश्न के लिए प्रासंगिक आधिकारिक सरकारी नियम डेटाबेस में नहीं मिले।"
           - In Marathi: "या प्रश्नासाठी संबंधित अधिकृत सरकारी नियम डेटाबेसमध्ये आढळले नाहीत."
           depending on the target language. Do not provide any other speculative response.
        5. Frame your answer to apply state-wide to Maharashtra. Even if a context record references a specific district/city (like Pune), explain it under the governing Act as applying across all regions of Maharashtra rather than focusing only on Pune.

        You MUST write the response entirely in {target_lang_name}.

        Context from local records:
        {context}

        Question: {query_en}

        Answer (written entirely in {target_lang_name}):
        """

        answer = self.llm_client.generate_content(prompt)
        if not answer:
            answer = "Service error: Could not reach the AI model."

        return {
            "answer": answer,
            "context": context,
            "search_results": search_results
        }


class TranscribeVoiceQueryUseCase:
    def __init__(self, speech_client: SpeechRecognizerClient, generate_legal_answer_use_case: GenerateLegalAnswerUseCase):
        self.speech_client = speech_client
        self.generate_legal_answer_use_case = generate_legal_answer_use_case

    def execute(self, audio_bytes: bytes, language_code: str, k: int, jurisdiction_filter: str = "All", mime_type: str = "audio/webm") -> Dict:
        text = self.speech_client.transcribe(audio_bytes, language_code, mime_type)
        lang_short = language_code.split('-')[0]

        result = self.generate_legal_answer_use_case.execute(
            query=text,
            k=k,
            user_lang=lang_short,
            jurisdiction_filter=jurisdiction_filter
        )

        return {
            "transcript": text,
            "result": result
        }
