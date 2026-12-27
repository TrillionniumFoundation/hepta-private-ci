"""Visit every tracked object at a fixed revision, including symlink payloads."""
import collections
import hashlib
import json
from pathlib import Path
import subprocess
import sys

BASE = "fd736034772fe27e3b7717aca8883909eea30843"
SYMBOLS = ("evaluate_joint_action_table_controlled_v1", "ModalityProjectorV1",
           "MultimodalStemProjectionV1", "with_evaluation_trust(", "with_intelligence_invocation_provider(",
           "modality_portfolio::SessionV1", "evaluate_generation_rollout_v1",
           "generate_actual_two_step", "fit_joint_transition_model_verified_v1")


def inventory(commit):
    raw = subprocess.check_output(["git", "ls-tree", "-r", "-z", "--full-tree", commit])
    root = collections.defaultdict(collections.Counter)
    hits = {s: {} for s in SYMBOLS}
    exts = collections.Counter()
    seen = set()
    path_hash = hashlib.sha256()
    with subprocess.Popen(["git", "cat-file", "--batch"], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as cat:
        for row in raw.rstrip(b"\0").split(b"\0"):
            head, path = row.split(b"\t", 1)
            mode, typ, oid = head.split()
            if typ != b"blob":
                raise ValueError("unvisited non-blob entry")
            cat.stdin.write(oid + b"\n")
            cat.stdin.flush()
            key, kind, size = cat.stdout.readline().split()
            data = cat.stdout.read(int(size))
            if (key != oid or kind != typ or len(data) != int(size) or cat.stdout.read(1) != b"\n"
                    or hashlib.sha1(b"blob " + size + b"\0" + data).hexdigest().encode() != oid):
                raise ValueError("tree identity")
            path_hash.update(row + b"\0" + hashlib.sha256(data).digest())
            seen.add(oid)
            name = path.decode()
            key = name.split("/")[0] if "/" in name else "(root)"
            counts = root[key]
            ext = Path(name).suffix.lower()
            exts[ext] += 1
            counts.update(files=1, bytes=len(data), links=int(mode == b"120000"))
            try:
                text = data.decode("utf8") if b"\0" not in data else None
            except UnicodeDecodeError:
                text = None
            if text is None:
                counts["opaque"] += 1
                continue
            counts.update(text=1, lines=text.count("\n") + int(bool(text) and not text.endswith("\n")))
            if ext in (".rs", ".py", ".hia", ".hepta"):
                for s in SYMBOLS:
                    if s in text:
                        hits[s][name] = text.count(s)
        cat.stdin.close()
        if cat.wait():
            raise RuntimeError("object stream")
    total = sum(root.values(), collections.Counter())
    return dict(commit=commit, unique_blobs=len(seen), total=total,
                stream_sha256=path_hash.hexdigest(), by_root=root,
                suffixes=dict(exts.most_common(25)), literal_file_hits=hits)


if __name__ == "__main__":
    print(json.dumps(inventory(sys.argv[1] if len(sys.argv) > 1 else BASE),
                     ensure_ascii=False, indent=2, sort_keys=True))
