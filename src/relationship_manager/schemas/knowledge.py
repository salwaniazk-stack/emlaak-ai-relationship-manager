from pydantic import BaseModel


class KnowledgeQuery(BaseModel):
    query: str
    language: str | None = None
