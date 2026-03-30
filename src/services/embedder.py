"""
Sentence-Transformers embedding wrapper.

Implements the Singleton pattern so the model (~80 MB) is loaded from disk
only once per process lifetime, avoiding repeated cold starts on every request.

The model is loaded **lazily** on first call to ``embed()``, not at import
time, so the application can start and pass health checks even before the
model files are fully downloaded.
"""

import logging
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class Embedder:
    """
    Singleton wrapper around a local sentence-transformers model.

    Attributes:
        _model_name: The HuggingFace model identifier to load.
        _model: The loaded ``SentenceTransformer`` instance, or ``None``
            until first use.

    Usage::

        embedder = Embedder("all-MiniLM-L6-v2")
        vectors = embedder.embed(["hello world", "another sentence"])
    """

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model: SentenceTransformer | None = None

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def embed(self, texts: list[str]) -> list[list[float]]:
        """
        Generate embeddings for a list of texts.

        Loads the model on first call (lazy initialisation).  Subsequent calls
        reuse the already-loaded model instance.

        Args:
            texts: Non-empty list of strings to embed.

        Returns:
            A list of float vectors, one per input text.  The vector
            dimensionality depends on the model (384 for all-MiniLM-L6-v2).

        Raises:
            RuntimeError: If the model cannot be loaded.
        """
        model = self._get_model()
        logger.debug("Embedding %d texts with model '%s'", len(texts), self._model_name)
        embeddings = model.encode(texts, convert_to_numpy=True)
        return [vec.tolist() for vec in embeddings]

    def warmup(self) -> None:
        """
        Force the model to load immediately.

        Call this during application startup so the first real request does not
        pay the model-loading latency.
        """
        logger.info("Warming up embedding model '%s' …", self._model_name)
        self._get_model()
        logger.info("Embedding model '%s' ready", self._model_name)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get_model(self) -> "SentenceTransformer":
        """Load the model if not already in memory and return it."""
        if self._model is None:
            try:
                from sentence_transformers import (
                    SentenceTransformer,  # type: ignore[import-untyped]
                )

                logger.info("Loading embedding model '%s' …", self._model_name)
                self._model = SentenceTransformer(self._model_name)
                logger.info("Embedding model '%s' loaded successfully", self._model_name)
            except Exception as exc:
                raise RuntimeError(
                    f"Failed to load embedding model '{self._model_name}': {exc}"
                ) from exc
        return self._model


# Module-level singleton — imported and used directly by services.
# The actual model name is injected at application startup via ``create_embedder()``.
_embedder_instance: Embedder | None = None


def create_embedder(model_name: str) -> Embedder:
    """
    Initialise the module-level singleton with the given model name.

    This must be called once during the application lifespan before
    ``get_embedder()`` is used.

    Args:
        model_name: HuggingFace model identifier, e.g. ``"all-MiniLM-L6-v2"``.

    Returns:
        The newly created ``Embedder`` instance.
    """
    global _embedder_instance
    _embedder_instance = Embedder(model_name)
    return _embedder_instance


def get_embedder() -> Embedder:
    """
    Return the module-level embedder singleton.

    Raises:
        RuntimeError: If ``create_embedder()`` has not been called yet.
    """
    if _embedder_instance is None:
        raise RuntimeError("Embedder not initialised — call create_embedder() at startup")
    return _embedder_instance
