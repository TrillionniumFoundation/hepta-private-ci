"""Exact historical bytes; current files must pass the original stable reader."""
from .contract import need

FILES = {
    "INPUT_MANIFEST.json": (4038, "b6d2861c39b179be92944c1842d0c64b5b23891ef7f0e81fa43b5845c487b998"),
    "image.pt": (282357, "d15731bcec16ef98f802b2a0f996966b5b7064917d1a5113c723ac5710c73185"),
    "speech.pt": (1148085, "3ec3adad97fc8c462ba53115d631481f27079d483b7c2a8a9ef5589d4deee018"),
    "image.config.json": (1267, "15e1ea37abf65fdcc5bbb32b3e5d9a0fcb989b5845bf4f97e950f5932520c6d9"),
    "speech.config.json": (1388, "d066de8b22d6d6865e252a40343853c46ca3a5cdaab3f860814af934181bb5a1"),
    "image.pixels.u8": (784, "22589161a47721b95718cd45ffad3781130fe95f41b65e83673de4c2b486609a"),
    "speech.pcm.s16le": (8192, "026ba206ea9a63ef266803ebf737d980ff684205e87a0f1e192eb299cd4ab2e2"),
    "speech.valid.u32le": (4, "15da93f3d02b661a5a0d9abead8df86e1ae1fccdfb48160f3984e56d9c976a63"),
}
TOTAL_BYTES = 1446115


def exact_file(name, declared=None):
    need(type(name) is str and name in FILES, "EXACT_OPTIMIZED_PRIVATE_NAME")
    size, sha = FILES[name]
    if declared is not None:
        need(type(declared) is dict and type(declared.get("bytes")) is int
             and declared["bytes"] == size and declared.get("sha256") == sha,
             "EXACT_OPTIMIZED_PRIVATE_IDENTITY")
    return size, sha
