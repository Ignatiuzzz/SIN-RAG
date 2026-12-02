import hashlib
import math
import os
from functools import lru_cache

from qdrant_client import QdrantClient, models
from qdrant_client.http.exceptions import UnexpectedResponse

from . import gateway


def model_id():
    mode = os.getenv("EMBEDDING_MODE", "local")
    if mode == "local":
        return mode, os.getenv(
            "LOCAL_EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
        )
    if mode == "gateway" and os.getenv("REMOTE_EMBEDDING_MODEL"):
        return mode, os.environ["REMOTE_EMBEDDING_MODEL"]
    raise ValueError("Configuración de embeddings incompleta.")


def collection():
    identity = "|".join((*model_id(), "chunks-v4", os.getenv("EMBEDDING_REVISION", "1")))
    return "normativa_" + hashlib.sha256(identity.encode()).hexdigest()[:24]


@lru_cache(maxsize=1)
def local_model(name):
    from fastembed import TextEmbedding

    return TextEmbedding(name, cache_dir=os.getenv("MODEL_CACHE", "/data/models"), threads=2)


def embed(texts):
    mode, name = model_id()
    if mode == "local":
        return [v.tolist() for v in local_model(name).embed(texts, batch_size=16)]
    result = gateway.request("embeddings", json={"model": "tributario-embeddings", "input": texts})
    entries = sorted(result["data"], key=lambda entry: entry["index"])
    if [entry["index"] for entry in entries] != list(range(len(texts))):
        raise gateway.ProviderUnavailable
    vectors = [entry["embedding"] for entry in entries]
    if any(not v or not all(math.isfinite(x) for x in v) for v in vectors):
        raise gateway.ProviderUnavailable
    return vectors


@lru_cache(maxsize=1)
def client():
    return QdrantClient(url=os.getenv("QDRANT_URL", "http://qdrant:6333"), timeout=20)


def ensure_collection(name, size):
    db = client()
    if not db.collection_exists(name):
        try:
            db.create_collection(
                name, vectors_config=models.VectorParams(size=size, distance=models.Distance.COSINE)
            )
        except UnexpectedResponse as err:
            if err.status_code != 409:
                raise


def index(name, chunks):
    vectors = embed([chunk.text for chunk in chunks])
    ensure_collection(name, len(vectors[0]))
    client().upsert(
        name,
        wait=True,
        points=[
            models.PointStruct(
                id=str(chunk.id),
                vector=vector,
                payload={
                    "document_id": chunk.job.version.document_id,
                    "version_id": chunk.job.version_id,
                    "job": chunk.job_id,
                    "page": chunk.page,
                },
            )
            for chunk, vector in zip(chunks, vectors, strict=True)
        ],
    )


def search(name, question, jobs):
    return (
        client()
        .query_points(
            name,
            query=embed([question])[0],
            query_filter=models.Filter(
                must=[models.FieldCondition(key="job", match=models.MatchAny(any=jobs))]
            ),
            limit=10,
            score_threshold=float(os.getenv("MIN_SCORE", ".42")),
            with_payload=False,
        )
        .points
    )


def discard_attempts(name, jobs):
    if jobs and client().collection_exists(name):
        client().delete(
            name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[models.FieldCondition(key="job", match=models.MatchAny(any=jobs))]
                )
            ),
            wait=True,
        )
