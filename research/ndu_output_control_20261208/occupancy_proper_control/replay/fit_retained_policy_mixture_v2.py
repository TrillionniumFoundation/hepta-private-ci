"""Global optimum over four measured routing laws under an explicitly finite replay law."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import sys

import numpy as np
import torch


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def check(ok, message):
    if not ok:
        raise ValueError(message)


def load(p):
    return json.loads(p.read_bytes())


def write(p, value):
    with p.open("x") as f:
        json.dump(value, f, sort_keys=True, indent=2, allow_nan=False)
        f.write("\n")


def solve(G, h):
    # All simplex faces included; independent linear-oracle dual gap validates the optimum.
    n = len(h)
    candidates = []
    for size in range(1, n + 1):
        for active in itertools.combinations(range(n), size):
            I = list(active)
            kkt = np.zeros((size + 1, size + 1))
            kkt[:size, :size] = G[np.ix_(I, I)]
            kkt[:size, -1] = kkt[-1, :size] = 1.
            result = np.linalg.lstsq(kkt, np.r_[h[I], 1.], rcond=1e-12)[0]
            z = result[:size]
            if z.min() < -1e-9 or abs(z.sum() - 1) > 1e-9:
                continue
            w = np.zeros(n)
            w[I] = np.maximum(0, z)
            w /= w.sum()
            value = float((5 + w @ G @ w - 2*w @ h) / 6)
            candidates.append((value, tuple(w), active))
    value, weights, active = min(candidates)
    w = np.array(weights)
    gradient = (G @ w - h)/3
    gap = float(w @ gradient - min(gradient))
    check(-1e-13 <= gap < 1e-9, "linear oracle did not certify mixture")
    return {"q": value, "H": 1/value, "weights": list(weights), "active_face": list(active),
            "numerical_gap": gap, "numerical_H_upper": 1/max(2/3, value-max(0.,gap))}


def main(args):
    protocol = load(args.protocol)
    check(sha(Path(__file__)) == protocol["source_sha256"], "source seal")
    sys.path.insert(0, str(args.base))
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import joint_kernel_v4 as kernel
    from experiments.multimodal_output_portfolio.joint_hepta_20261029 import observable_codec_v3 as codec
    check(sha(Path(kernel.__file__)) == protocol["kernel_sha256"] and
          sha(Path(codec.__file__)) == protocol["codec_sha256"], "registered law")
    arms = protocol["arms"]
    groups = {}
    counts = {"scoring_leaves": 0, "file_reads_checked": 0, "historical_blocks": 0,
              "new_neural_forwards": 0, "new_emissions": 0, "new_optimizer_updates": 0}
    replay = []
    for b, pin in enumerate(protocol["blocks"]):
        root = args.study / f"BLOCK-{b:02d}" / "RAW"
        check(sha(root/"COMPLETE_TREE.json") == pin["complete_tree_sha256"], "original tree")
        index = load(root/"COMPLETE_TREE.json")["files"]
        def admitted(p):
            info = index[str(p.relative_to(root))]
            check(p.stat().st_size == info["bytes"] and sha(p) == info["sha256"], "original member")
            counts["file_reads_checked"] += 1
            return p
        check(sha(admitted(root/"RESULT.json")) == pin["result_sha256"], "original result")
        result = load(root/"RESULT.json")
        catalog = load(admitted(root/"CATALOG"/"CATALOG.json"))
        group_id = result["public_id"]
        c = next(row for row in catalog["classes"] if row["public_id"] == group_id)
        targets = []
        for i in c["case_indices"]:
            p = admitted(root/"CATALOG"/f"CASE-{i:04d}"/"TARGET.npz")
            with np.load(p, allow_pickle=False) as z:
                targets.append(codec.validate_observation({k: z[k] for k in codec.SHAPES}))
        if group_id not in groups:
            groups[group_id] = {"targets": targets, "blocks": [], "leaves": {a: [] for a in arms}}
        group = groups[group_id]
        check(len(targets) == len(group["targets"]) and all(np.array_equal(t[k], u[k]) for t,u in
              zip(targets,group["targets"],strict=True) for k in codec.SHAPES), "inconsistent posterior")
        group["blocks"].append(b)
        for arm in arms:
            folder = root / ("recursive_value-"+arm)
            events = [load(admitted(p)) for p in sorted(folder.glob("event-*.json"))]
            events = [s["data"] for s in events if s.get("role") == "offline-conditional-evaluation"]
            check(len(events) == 16 and {tuple(e["address"]) for e in events} ==
                  {(b, "value", i, j, "score") for i in range(4) for j in range(4)}, "J4 evaluation addresses")
            # A sha may repeat within or between arms. Every address keeps one atom of the prescribed mass.
            by_sha = {}
            for p in (folder/"native"/"QUERIES").glob("*-leaf/GENERATION.pt"):
                digest = index[str(p.relative_to(root))]["sha256"]
                by_sha.setdefault(digest, []).append(p)
            for e in events:
                digest = e["native_generation_packet_sha256"]
                p = by_sha[digest][0]
                packet = torch.load(admitted(p), map_location="cpu", weights_only=True)
                media_dir = p.parent / "MEDIA"
                for f in media_dir.iterdir():
                    admitted(f)
                obs, _ = codec.read_observation(media_dir)
                pp = [v.detach().cpu().numpy().astype(np.float64) for v in packet["text_probabilities"]]
                check([v.shape for v in pp] == [(63,),(17,)] and all(np.min(v)>=0 and abs(v.sum()-1)<1e-12 for v in pp), "text weights")
                pp = [v/v.sum() for v in pp]
                check(e["public_id"]==group_id and [r["case_index"] for r in e["member_groups"]]==c["case_indices"], "posterior")
                group["leaves"][arm].append((obs, pp, e["conditional_kernel"]))
                replay.append({"block":b,"arm":arm,"public_id":group_id,"address":e["address"],"generation_sha256":digest})
                counts["scoring_leaves"] += 1
        counts["historical_blocks"] += 1
    def integrated(A, B):
        left, (p1, p2), _ = A
        right, (v1, v2), _ = B
        dist = kernel.continuous_squared_distance(left, right)
        same1, same2 = float(p1 @ v1), float(p2 @ v2)
        # Integrate two independent pairs of categorical heads on their full 63 x 17 domains.
        return sum(np.exp(-dist/(2*s*s)) *
                   (same1 + np.exp(-1/(2*s*s))*(1-same1)) *
                   (same2 + np.exp(-1/(2*s*s))*(1-same2)) for s in kernel.BANDWIDTHS)/len(kernel.BANDWIDTHS)
    global_G = np.zeros((4,4))
    global_h = np.zeros(4)
    rows = []
    max_target_error = 0.
    for key, g in sorted(groups.items()):
        targets = [(t, [np.eye(n)[v] for n,v in zip((63,17), t["text"], strict=True)], None) for t in g["targets"]]
        atom_sets = [g["leaves"][a] for a in arms]
        h = np.zeros(4)
        G = np.zeros((4,4))
        for a,A in enumerate(atom_sets):
            hvals = [np.mean([integrated(x,y) for y in targets]) for x in A]
            max_target_error = max(max_target_error, max(abs(z-x[2]) for z,x in zip(hvals,A,strict=True)))
            h[a] = np.mean(hvals)
            for b,B in enumerate(atom_sets[:a+1]):
                G[a,b] = G[b,a] = np.mean([integrated(x,y) for x in A for y in B])
        check(np.linalg.eigvalsh(G).min() > -1e-11, "kernel Gram")
        weight = len(g["blocks"])/4
        global_G += weight*G
        global_h += weight*h
        ideal_q = (5 - np.mean([integrated(x,y) for x in targets for y in targets]))/6
        rows.append({"public_id":key,"blocks":g["blocks"],"mass":weight,"leaf_counts":[len(a) for a in atom_sets],
                     "target_members":len(targets),"G":G.tolist(),"h":h.tolist(),"ideal_q_for_unrestricted_law":ideal_q,
                     "fixed_route_q":((5+np.diag(G)-2*h)/6).tolist(),"best_feasible_mixture":solve(G,h)})
    check(max_target_error < 1e-12 and counts["scoring_leaves"]==256 and len(rows)==3, "original target integration parity")
    q_conditional = sum(row["mass"]*row["best_feasible_mixture"]["q"] for row in rows)
    args.out.mkdir(exist_ok=False)
    write(args.out/"LEAF_IDENTITIES.json", replay)
    write(args.out/"RESULT.json", {"profile":protocol["profile"],"scientific_counts":counts,"arms":arms,
          "per_visible_input":rows,"best_single_fixed_route_q":float(((5+np.diag(global_G)-2*global_h)/6).min()),
          "all_single_fixed_route_q":((5+np.diag(global_G)-2*global_h)/6).tolist(),"one_shared_mixture":solve(global_G,global_h),
          "visible_input_mixture_q":q_conditional,"visible_input_mixture_H":1/q_conditional,
          "max_error_vs_original_target_integration":max_target_error,"protocol_sha256":sha(args.protocol),
          "leaf_identity_sha256":sha(args.out/"LEAF_IDENTITIES.json")})
    print(sha(args.out/"RESULT.json"))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    for key in ("study","protocol","base","out"):
        parser.add_argument("--"+key,type=Path,required=True)
    main(parser.parse_args())
