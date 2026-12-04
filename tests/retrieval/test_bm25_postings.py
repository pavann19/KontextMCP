"""Compare postings search against an independent full-document scoring loop."""
import random
import pytest
from app.ingestion.chunker import LegalChunk
from app.retrieval.bm25 import BilingualBM25Retriever


def chunk(index, text):
    return LegalChunk(chunk_id=str(index), doc_id=str(index), language="en" if index % 2 else "de",
                      article_id="Article 9", title="Fixture", chapter="Test", text=text,
                      context_header="", full_content=text, token_count=len(text.split()), char_length=len(text))


def exhaustive(retriever, query, top_k, language):
    scores = [0.0] * len(retriever.chunks)
    for term in retriever.tokenize(query):
        for index, frequencies in enumerate(retriever.term_freqs):
            if language and retriever.chunks[index].language != language.lower():
                continue
            tf = frequencies.get(term, 0)
            if tf:
                denominator = tf + retriever.k1 * (1 - retriever.b + retriever.b * retriever.doc_lengths[index] / retriever.avg_doc_len)
                scores[index] += retriever.idf[term] * (tf * (retriever.k1 + 1) / denominator)
    ordered = sorted((i for i, score in enumerate(scores) if score > 0), key=lambda i: scores[i], reverse=True)[:top_k]
    return [(retriever.chunks[i].chunk_id, scores[i]) for i in ordered]


@pytest.mark.parametrize("language", [None, "en", "de", "EN", "unknown"])
def test_postings_preserve_exact_scores_ties_and_language_filter(language):
    generator = random.Random(7319)
    words = ["risk", "governance", "oversight", "daten", "privacy", "accuracy", "transparenz"]
    retriever = BilingualBM25Retriever()
    retriever.index([chunk(i, " ".join(generator.choices(words, k=generator.randint(1, 30)))) for i in range(80)])
    for query in ["risk", "risk risk privacy", "unknown", "the and", "daten transparenz", "governance"]:
        actual = [(c.chunk_id, score) for c, score in retriever.search(query, 7, language)]
        assert actual == exhaustive(retriever, query, 7, language)


def test_reindex_clears_stale_postings_and_empty_index_is_searchable():
    retriever = BilingualBM25Retriever()
    retriever.index([chunk(1, "risk"), chunk(2, "privacy")])
    retriever.index([chunk(3, "oversight")])
    assert retriever.search("risk") == []
    assert retriever.search("oversight")[0][0].chunk_id == "3"
    assert retriever.search("oversight", top_k=0) == []
    retriever.index([])
    assert retriever.search("oversight") == []
