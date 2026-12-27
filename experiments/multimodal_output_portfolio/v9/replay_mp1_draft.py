"""Replay every supported draft/plan against all 16 possible observations."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from mp1 import Trace, digest
from mp1_draft import trees


def plan_stream(case, mode):
    seen = set()
    for part in case[mode]["mixture"]:
        if part["weight"] <= 0:
            raise ValueError("invalid support")
        key = part["policy"]
        choices = enumerate(key) if mode.endswith("prior") else [tuple(key)]
        for d, j in choices:
            if (d, j) in seen:
                continue
            seen.add((d, j))
            if case["feedback"]:
                yield d, trees()[j]
            else:
                mask = [m for m in range(16) if m.bit_count() <= 2][j]
                plan = ()
                for i in reversed(range(4)):
                    if mask >> i & 1:
                        plan = (i, plan, plan)
                yield d, plan


def replay(binary, cases):
    req, rep = hashlib.sha256(), hashlib.sha256()
    n, selected, paths, rows = 0, 0, 0, 0
    for k, case in enumerate(cases):
        for mode in ("prior", "joint", "capped_prior", "capped_joint"):
            if mode not in case:
                continue
            support = list(plan_stream(case, mode))
            paths += len(support)
            traces = []
            for d, plan in support:
                for r in range(16):
                    n += 1
                    y, tree = d, plan
                    state = [digest(bytes([i, d >> i & 1])) for i in range(4)]
                    trace = Trace(n, k, digest(f"draft-q-{k}".encode()), state)
                    while True:
                        winner = tree[0] + 1 if tree else 0
                        # Transport only. This carries the already sampled action.
                        if trace.choose([int(j == winner) for j in range(5)]) != winner:
                            raise ValueError("transport mismatch")
                        selected += 1
                        if winner == 0:
                            outputs = [digest(bytes([255, j, y >> j & 1])) for j in range(4)]
                            trace.emitted(outputs)
                            traces.append(trace)
                            break
                        i, left, right = tree
                        bit = (r >> i) & 1
                        y = y & ~(1 << i) | bit << i
                        state[i] = digest(bytes([i, bit]))
                        trace.refined(state)
                        tree = right if bit else left
            payload = "".join(t.tsv() for t in traces).encode("ascii")
            output = subprocess.run([str(binary.resolve())], input=payload, capture_output=True,
                                    timeout=45, check=True).stdout
            req.update(payload)
            rep.update(output)
            replies = output.decode("ascii").splitlines()
            offset = 0
            for trace in traces:
                end = offset + trace.tsv().count("\n")
                trace.verify("\n".join(replies[offset:end]))
                offset = end
            if offset != len(replies):
                raise ValueError("extra replies")
            rows += offset
    return dict(support_pairs=paths, sessions=n, decisions=selected, rows=rows,
                request_sha256=req.hexdigest(), response_sha256=rep.hexdigest())


if __name__ == "__main__":
    frozen = json.loads(Path(__file__).with_name("mp1_draft_results.json").read_text())
    print(json.dumps(replay(Path(sys.argv[1]), frozen["cases"]), sort_keys=True, indent=2))
