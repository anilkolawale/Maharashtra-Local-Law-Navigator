from dataclasses import dataclass

@dataclass
class LawRecord:
    id: int
    category: str
    title: str
    description: str
    applicable_act: str
    penalty: str
    authority: str
    jurisdiction: str

    def to_searchable_string(self) -> str:
        """Converts the record into a single searchable string for vector embeddings."""
        return (
            f"Category: {self.category}\n"
            f"Title: {self.title}\n"
            f"Description: {self.description}\n"
            f"Applicable Act: {self.applicable_act}\n"
            f"Penalty: {self.penalty}\n"
            f"Authority: {self.authority}\n"
            f"Jurisdiction: {self.jurisdiction}"
        )

@dataclass
class SearchResult:
    record: LawRecord
    score: float
