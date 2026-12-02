"""Deterministic tools for selecting, versioning and evaluating the context given to coding agents.

Nothing here calls an AI model. Ranking is lexical (BM25), token counts are an
approximation, and every decision is recorded with its reason so it can be
inspected and reproduced.
"""

__version__ = "0.1.0"
