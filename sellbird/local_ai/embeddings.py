"""Local Sentence-Transformers embedding engine (100% offline-capable).

Uses `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0 license, ~90 MB)
cached locally under `data/models/embeddings/` so semantic ICP matching,
prospect similarity scoring, and deterministic fallback classification run
completely offline and on CPU in milliseconds.
"""

from __future__ import annotations

import hashlib
import logging
import math
import os
import re
from pathlib import Path
from typing import Sequence

from sellbird.paths import PROJECT_ROOT

logger = logging.getLogger("sellbird.local_ai.embeddings")

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
EMBEDDING_LICENSE = "Apache-2.0"
LOCAL_EMBEDDING_DIR = PROJECT_ROOT / "data" / "models" / "embeddings" / "all-MiniLM-L6-v2"

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


class LocalEmbeddingEngine:
    """Offline-first local embedding provider powered by Sentence-Transformers."""

    def __init__(
        self,
        model_name: str = DEFAULT_EMBEDDING_MODEL,
        local_dir: Path | None = None,
    ):
        self.model_name = model_name
        self.local_dir = Path(local_dir) if local_dir else LOCAL_EMBEDDING_DIR
        self._model = None
        self._backend = "uninitialized"
        self._load_error = ""

    @property
    def backend_info(self) -> dict:
        return {
            "model_name": self.model_name,
            "license": EMBEDDING_LICENSE,
            "local_dir": str(self.local_dir),
            "cached_locally": self.is_cached_locally(),
            "active_backend": self._backend,
            "load_error": self._load_error,
        }

    def is_cached_locally(self) -> bool:
        return self.local_dir.exists() and any(self.local_dir.iterdir())

    def ensure_local_cache(self) -> bool:
        """Download model once (while online) and save to local_dir for offline use."""
        if self.is_cached_locally():
            return True
        try:
            from sentence_transformers import SentenceTransformer

            self.local_dir.parent.mkdir(parents=True, exist_ok=True)
            model = SentenceTransformer(self.model_name, device="cpu")
            model.save(str(self.local_dir))
            self._model = model
            self._backend = "sentence_transformers_local"
            self._load_error = ""
            logger.info("Cached Sentence-Transformers model locally at %s", self.local_dir)
            return True
        except Exception as exc:
            self._load_error = str(exc)
            logger.warning("Could not pre-cache Sentence-Transformers model: %s", exc)
            return False

    def _load_model(self):
        if self._model is not None:
            return self._model

        try:
            from sentence_transformers import SentenceTransformer

            # Always prefer the explicit local directory first (100% offline-safe)
            if self.is_cached_locally():
                os.environ["HF_HUB_OFFLINE"] = "1"
                os.environ["TRANSFORMERS_OFFLINE"] = "1"
                self._model = SentenceTransformer(
                    str(self.local_dir),
                    device="cpu",
                    local_files_only=True,
                )
                self._backend = "sentence_transformers_local"
                self._load_error = ""
                return self._model

            # Next try HuggingFace local cache without network access
            try:
                self._model = SentenceTransformer(
                    self.model_name,
                    device="cpu",
                    local_files_only=True,
                )
                self._backend = "sentence_transformers_hf_cache"
                self._load_error = ""
                return self._model
            except Exception:
                # If online and not yet cached, download and immediately persist locally
                if os.environ.get("HARVEY_STRICT_OFFLINE", "0") != "1":
                    self.local_dir.parent.mkdir(parents=True, exist_ok=True)
                    model = SentenceTransformer(self.model_name, device="cpu")
                    model.save(str(self.local_dir))
                    self._model = model
                    self._backend = "sentence_transformers_local"
                    self._load_error = ""
                    return self._model
                raise
        except Exception as exc:
            self._load_error = str(exc)
            self._backend = "deterministic_hash_fallback"
            logger.warning(
                "Sentence-Transformers model not locally cached (%s); "
                "using deterministic local hash-vector fallback.",
                exc,
            )
            return None

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a sequence of strings into normalized float vectors locally."""
        cleaned = [(t or "").strip() for t in texts]
        if not cleaned:
            return []

        model = self._load_model()
        if model is not None:
            vectors = model.encode(
                cleaned,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return [vec.tolist() for vec in vectors]

        # Deterministic local bag-of-ngrams hashing fallback (never touches network)
        return [self._hash_embed(t) for t in cleaned]

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    @staticmethod
    def _hash_embed(text: str, dims: int = 384) -> list[float]:
        vec = [0.0] * dims
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec
        for tok in tokens:
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=4).digest()
            idx = int.from_bytes(digest, "little") % dims
            vec[idx] += 1.0
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    @staticmethod
    def cosine_similarity(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
        if not vec_a or not vec_b or len(vec_a) != len(vec_b):
            return 0.0
        dot = sum(a * b for a, b in zip(vec_a, vec_b))
        norm_a = math.sqrt(sum(a * a for a in vec_a))
        norm_b = math.sqrt(sum(b * b for b in vec_b))
        if norm_a == 0.0 or norm_b == 0.0:
            return 0.0
        return max(-1.0, min(1.0, dot / (norm_a * norm_b)))

    def text_similarity(self, text_a: str, text_b: str) -> float:
        """Compute semantic similarity in [0.0, 1.0] between two texts locally."""
        va, vb = self.embed_texts([text_a, text_b])
        sim = self.cosine_similarity(va, vb)
        return round(max(0.0, min(1.0, sim)), 4)


_GLOBAL_ENGINE: LocalEmbeddingEngine | None = None


def get_embedding_engine() -> LocalEmbeddingEngine:
    global _GLOBAL_ENGINE
    if _GLOBAL_ENGINE is None:
        _GLOBAL_ENGINE = LocalEmbeddingEngine()
    return _GLOBAL_ENGINE
