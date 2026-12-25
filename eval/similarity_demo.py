"""Do translations land close together in the vector space?

Usage: python -m eval.similarity_demo
"""
import numpy as np

from src.embed import embed

TEXTS = {
    "probation (en)": "How long is probation?",
    "probation (ar)": "ما هي مدة فترة التجربة؟",
    "unrelated (en)": "The cat is sleeping on the sofa.",
}

if __name__ == "__main__":
    v = np.array([e["dense"] for e in embed(list(TEXTS.values()))])
    print("vector length:", np.linalg.norm(v, axis=1).round(3))
    print(" " * 16, *(f"{name:>15}" for name in TEXTS))
    for name, row in zip(TEXTS, v @ v.T):  # dot product = cosine, all lengths are 1
        print(f"{name:16}", *(f"{x:15.3f}" for x in row))
