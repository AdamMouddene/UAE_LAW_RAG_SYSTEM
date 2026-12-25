"""Text -> vectors, with BGE-M3.

One pass gives two representations of each text:
- dense: 1024 numbers describing its meaning
- sparse: a weight for each token that appears in it (used for hybrid search)
"""
from functools import lru_cache

MODEL = "BAAI/bge-m3"
REVISION = "5617a9f61b028005a4858fdac845db406aefb181"  # pinned: vectors must stay comparable
UNUSED_FILES = ["onnx/*", "imgs/*", "*.DS_Store"]  # a second 2 GB copy, pictures
MAX_TOKENS = 1024


@lru_cache
def model():
    import torch
    from FlagEmbedding import BGEM3FlagModel
    from huggingface_hub import snapshot_download

    gpu = torch.cuda.is_available()
    path = snapshot_download(MODEL, revision=REVISION, ignore_patterns=UNUSED_FILES)
    return BGEM3FlagModel(path, use_fp16=gpu, devices="cuda:0" if gpu else "cpu")


def embed(texts: list[str]) -> list[dict]:
    out = model().encode(texts, batch_size=8, max_length=MAX_TOKENS,
                         return_dense=True, return_sparse=True)
    return [{"dense": dense.tolist(),
             "idx": [int(token) for token in weights],
             "val": [float(w) for w in weights.values()]}
            for dense, weights in zip(out["dense_vecs"], out["lexical_weights"])]


def token_count(text: str) -> int:
    return len(model().tokenizer(text)["input_ids"])
