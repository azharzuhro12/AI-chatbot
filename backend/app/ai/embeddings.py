from difflib import SequenceMatcher
import hashlib
import math
import re
from abc import ABC, abstractmethod
from typing import Dict, List, Set
import httpx
from app.core.config import settings

# Common Indonesian conversational & typo normalizations
TYPO_NORMALIZATION_MAP: Dict[str, str] = {
    "perusahan": "perusahaan",
    "perushaan": "perusahaan",
    "prusahaan": "perusahaan",
    "namnya": "nama",
    "namanya": "nama",
    "bagaiamna": "bagaimana",
    "bgmn": "bagaimana",
    "gimana": "bagaimana",
    "gmn": "bagaimana",
    "carnya": "cara",
    "caranya": "cara",
    "karywan": "karyawan",
    "kryawan": "karyawan",
    "pegawai": "karyawan",
    "reimburs": "reimbursement",
    "reimburse": "reimbursement",
    "reimbus": "reimbursement",
    "rembes": "reimbursement",
    "onbording": "onboarding",
    "cuty": "cuti",
    "gajih": "gaji",
    "pasword": "password",
    "sandi": "password",
}

# Bilingual Indonesian <-> English enterprise concept expansion dictionary
BILINGUAL_CONCEPT_GROUPS: List[Set[str]] = [
    {"perusahaan", "company", "profil", "profile", "nama", "nusantara", "organisasi", "industri", "tentang", "bergerak", "bidang"},
    {"cuti", "leave", "annual", "tahunan", "timeoff", "vacation", "carry"},
    {"sakit", "sick", "medical", "dokter", "rawat", "kesehatan"},
    {"reimbursement", "reimburse", "klaim", "claim", "expense", "penggantian", "kwitansi", "pencairan"},
    {"onboarding", "orientasi", "induction", "ktp", "npwp", "bpjs", "ijazah", "paklaring"},
    {"wfh", "wfo", "remote", "hybrid", "absensi", "kehadiran", "attendance", "lembur", "overtime", "jam"},
    {"gaji", "payroll", "salary", "tunjangan", "allowance", "thr", "bonus", "kompensasi"},
    {"keamanan", "security", "password", "sandi", "vpn", "mfa", "2fa", "phishing", "insiden"},
    {"perjalanan", "dinas", "travel", "hotel", "tiket", "pesawat", "akomodasi", "diem"},
    {"resign", "pengunduran", "offboarding", "terminasi", "phk"},
]

STOPWORDS: Set[str] = {
    "yang", "dan", "di", "ke", "dari", "untuk", "pada", "dengan", "adalah", "ini", "itu",
    "atau", "apa", "bagaimana", "berapa", "saja", "jika", "dalam", "oleh", "sebagai",
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "what",
    "how", "many", "much", "can", "will", "about", "into", "their", "our", "your",
}


def normalize_token(tok: str) -> str:
    if tok in TYPO_NORMALIZATION_MAP:
        return TYPO_NORMALIZATION_MAP[tok]
    # Also fuzzy-match against concept vocabulary for unforeseen typos (e.g. "perusahan", "reimbursment")
    if len(tok) >= 5:
        for group in BILINGUAL_CONCEPT_GROUPS:
            for cand in group:
                if len(cand) >= 5 and abs(len(tok) - len(cand)) <= 2:
                    if SequenceMatcher(None, tok, cand).ratio() >= 0.78:
                        return cand
    return tok


def tokenize_semantic(text: str) -> List[str]:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", " ", text.lower())
    raw_tokens = [
        normalize_token(t)
        for t in cleaned.split()
        if len(t) >= 2 and t not in STOPWORDS
    ]
    expanded: List[str] = list(raw_tokens)
    token_set = set(raw_tokens)
    for idx, group in enumerate(BILINGUAL_CONCEPT_GROUPS):
        overlap = token_set.intersection(group)
        if overlap:
            concept_tag = f"__concept_{idx}__"
            expanded.extend([concept_tag] * (2 + len(overlap)))
            for syn in group:
                if syn not in token_set:
                    expanded.append(syn)
    return expanded


class BaseEmbeddingProvider(ABC):
    @abstractmethod
    def embed_text(self, text: str) -> List[float]:
        pass

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        return [self.embed_text(t) for t in texts]


class DeterministicMultilingualEmbeddingProvider(BaseEmbeddingProvider):
    """
    384-dimensional L2-normalized multilingual semantic embedding engine.
    Combines word unigrams, bigrams, character trigrams, and bilingual enterprise concept clusters.
    Provides deterministic, sub-millisecond vector embeddings compatible with pgvector(384).
    """

    def __init__(self, dimension: int = 384) -> None:
        self.dimension = dimension

    def embed_text(self, text: str) -> List[float]:
        vec = [0.0] * self.dimension
        if not text or not text.strip():
            return vec

        tokens = tokenize_semantic(text)
        if not tokens:
            tokens = text.lower().split()

        features: List[tuple[str, float]] = []
        for tok in tokens:
            weight = 2.6 if tok.startswith("__concept_") else 1.5
            features.append((f"w:{tok}", weight))
            # Character 3-grams for morphological/typo resilience (Indonesian prefixes/suffixes)
            if not tok.startswith("__concept_") and len(tok) >= 4:
                for i in range(len(tok) - 2):
                    features.append((f"c3:{tok[i:i+3]}", 0.35))

        # Word bigrams
        raw_words = [t for t in tokens if not t.startswith("__concept_")]
        for i in range(len(raw_words) - 1):
            features.append((f"bi:{raw_words[i]}_{raw_words[i+1]}", 1.1))

        for feat, weight in features:
            digest = hashlib.md5(feat.encode("utf-8")).digest()
            idx1 = int.from_bytes(digest[0:2], "little") % self.dimension
            sign1 = 1.0 if (digest[2] & 1) == 0 else -1.0
            idx2 = int.from_bytes(digest[3:5], "little") % self.dimension
            sign2 = 1.0 if (digest[5] & 1) == 0 else -1.0
            vec[idx1] += sign1 * weight
            vec[idx2] += sign2 * (weight * 0.5)

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 1e-9:
            vec = [round(v / norm, 6) for v in vec]
        return vec


class RemoteGeminiEmbeddingProvider(BaseEmbeddingProvider):
    """Uses Gemini text-embedding-004 when configured, with automatic fallback."""

    def __init__(self, api_key: str, dimension: int = 384) -> None:
        self.api_key = api_key
        self.dimension = dimension
        self.fallback = DeterministicMultilingualEmbeddingProvider(dimension=dimension)

    def embed_text(self, text: str) -> List[float]:
        if not self.api_key:
            return self.fallback.embed_text(text)
        try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/text-embedding-004:embedContent?key={self.api_key}"
            resp = httpx.post(
                url,
                json={
                    "model": "models/text-embedding-004",
                    "content": {"parts": [{"text": text[:4000]}]},
                    "outputDimensionality": self.dimension,
                },
                timeout=8.0,
            )
            if resp.status_code == 200:
                values = resp.json().get("embedding", {}).get("values", [])
                if len(values) == self.dimension:
                    return values
        except Exception:
            pass
        return self.fallback.embed_text(text)


def get_embedding_provider() -> BaseEmbeddingProvider:
    if settings.EMBEDDING_PROVIDER.lower() == "gemini" and settings.LLM_API_KEY:
        return RemoteGeminiEmbeddingProvider(
            api_key=settings.LLM_API_KEY,
            dimension=settings.EMBEDDING_DIMENSION,
        )
    return DeterministicMultilingualEmbeddingProvider(
        dimension=settings.EMBEDDING_DIMENSION
    )


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a < 1e-9 or norm_b < 1e-9:
        return 0.0
    return max(0.0, min(1.0, dot / (norm_a * norm_b)))


def keyword_overlap_score(query: str, content: str, doc_title: str = "") -> float:
    q_clean = re.sub(r"[^a-zA-Z0-9_]+", " ", query.lower())
    c_clean = re.sub(r"[^a-zA-Z0-9_]+", " ", (content + " " + doc_title).lower())
    q_raw = [
        normalize_token(t)
        for t in q_clean.split()
        if len(t) >= 2 and t not in STOPWORDS
    ]
    if not q_raw:
        return 0.0

    c_raw_set = {normalize_token(t) for t in c_clean.split() if len(t) >= 2}
    q_expanded: Dict[str, float] = {t: 1.0 for t in q_raw}
    for group in BILINGUAL_CONCEPT_GROUPS:
        if set(q_raw).intersection(group):
            for syn in group:
                if syn not in q_expanded:
                    q_expanded[syn] = 0.75

    matched_weight = 0.0
    for qt, weight in q_expanded.items():
        if qt in c_raw_set:
            matched_weight += weight
        elif len(qt) >= 6:
            # Check substring or strict single-char typo edit distance >= 0.84
            best_fuzzy = 0.0
            for ct in c_raw_set:
                if len(ct) < 6:
                    continue
                if qt in ct or ct in qt:
                    best_fuzzy = 0.85
                    break
                if abs(len(qt) - len(ct)) <= 2:
                    ratio = SequenceMatcher(None, qt, ct).ratio()
                    if ratio >= 0.84 and ratio > best_fuzzy:
                        best_fuzzy = ratio
            if best_fuzzy > 0:
                matched_weight += weight * 0.75

    if matched_weight < 0.55:
        return 0.0

    score = matched_weight / max(len(q_raw), 1)
    return min(1.0, score)
