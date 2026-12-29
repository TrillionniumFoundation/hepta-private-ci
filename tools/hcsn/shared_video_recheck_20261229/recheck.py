"""Public and restricted-input checks for the sealed three-size motion comparison."""
import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from exact import BASE, P, SEAL, SIZES, TAGS, arrays, check, frames, read, sha, verify
from controls import controls

DOCS = "research/hcsn_shared_video_recheck_20261229"
PINS_SHA = "cb6243818f962ca60b4ec7a99caa4c0615637db89c782ae8006344cc0e39c74c"
REPORT_SHA = "72c6c7d5abe5d4e08ae3dbd8930c38f9ee0d7a475cf4f2cc5ea2d6c49cca2e41"
VIDEO = "research/hcsn_shared_video_20261229/"
SPEECH = "research/hcsn_spoken_digits_20261229/"
DISTANCE = "tools/hcsn/spoken_digits_20261229/distance_v2.hepta"
ISSUER = "tools/hcsn/shared_video_20261229/issue.py"


def metadata(path):
    raw = read(path/"PINS.json", 10000)
    check(sha(raw) == PINS_SHA, "metadata")
    p = json.loads(raw)
    seq = p["chain"]
    check(seq[0]["sha"] == p["frozen"] and seq[-1]["sha"] == p["issued"] and
          all(a["sha"] == b["parent"] and a["date"] < b["date"] for a, b in zip(seq,seq[1:])),
          "public order")
    return p


def source_bindings(repo, p):
    """Check known files from an immutable public checkout without running them."""
    issued = None
    for rel, ids in p["source"].items():
        raw = read(repo/rel, 100000)
        check(sha(raw) == ids["sha256"] and
              hashlib.sha1(b"blob %d\x00" % len(raw) + raw).hexdigest() == ids["git_blob"],
              "source identity")
        if rel == VIDEO+"ISSUED.json":
            check(sha(raw) == SEAL, "published catalog")
            issued = json.loads(raw)
        if rel.endswith("/MODEL.json"):
            obj = json.loads(raw)
            s = {k: obj[k] for k in ("label","shape","actual","base","readout","readout_parameters",
                                      "parameters","tensors","implementation","changed")}
            s["modified_tensors"] = len(obj["edits"])
            s["sum_change"] = sum(v["changed"] for v in obj["edits"].values())
            check(s == p["speech"][obj["label"]], "speech binding")
    check(issued is not None, "public catalog missing")
    return issued


def probe_digest(width):
    # DCT modes 33 through 64. All widths make the exact zero test vacuous here.
    i, j = np.ogrid[33:65, 0:width]
    v = math.pi/width*(j+.5)*i
    d = np.cos(v)*math.sqrt(2./width)
    d[((2*j+1)*i)%(2*width) == width] = 0
    return sha((d/(math.sqrt(width)/8)).astype("<f4").tobytes())


def identities(p, log):
    check(log["issuer"] == p["source"][ISSUER]["sha256"] and
          log["hia"]["source"] == p["source"][DISTANCE]["sha256"] and
          log["hia"]["artifact_sha256"] == "8b193eb71ddf16b1abacc210e54a1dd88ed590c17a0c7f527ba1e4f36d1de148"
          and log["readouts"] == 792064 and set(log["catalog"]) == set(TAGS), "issuer")
    check(set(log["reports"]) == set(p["speech"]) == {"original", *SIZES}, "scope")
    summary = {}
    for tag, r in log["reports"].items():
        s = p["speech"][tag]
        n, layers = s["shape"]
        check(r["actual"] == s["actual"] and r["parent"] == s["base"] and
              r["readout"] == s["readout"] == probe_digest(n) and s["readout_parameters"] == n*32 and
              s["implementation"] == log["stem_code"] == p["source"]["tools/hcsn/spoken_digits_20261229/edit.py"]["sha256"]
              and r["tensors"] == s["tensors"] == 8*layers+16 and s["changed"] == s["sum_change"] and
              s["modified_tensors"] == (0 if tag == "original" else 4*layers+1), "model ids")
        check(len(r["trace"]) == 4, "batch count")
        for t in r["trace"]:
            check(set(t["outputs"]) == {"ACT","CTRL","LEARN","MEM","PERC","PRED","VERIFY"} and
                  all(len(bytes.fromhex(d)) == 32 for d in (t["state"],t["projected"],*t["outputs"].values())),
                  "trace metadata")
        body = 4*layers*(n*n+n) + 33*n
        heads = 28*(n+1)
        check(r["parameters"] == s["parameters"] == body+heads, "parameters")
        summary[tag] = dict(
            parameters_in_stream=body+heads, changed_in_speech_edit=s["changed"],
            separate_probe_parameters=32*n, consumed_probe_rows=26, tensors=r["tensors"],
            unused_head_parameters_for_pixels=heads, always_zero_input_weights=4*n,
            upper_bound_body_scalars_reaching_pixels=body-4*n,
            reported_forward_seconds=r["seconds"], process_peak_so_far_kib=r["peak_kib"])
    check(log["reports"]["original"]["readout"] == log["reports"]["0.1B"]["readout"],
          "anchor probe")
    return dict(summary=summary, trace_count=16, head_digests=112, issued_seconds=log["seconds"],
                recomputed_model=False, recomputed_native_hia=False)


def publication_sanity(results):
    by_tag = results["scores"]
    check(results["prediction_seal"] == SEAL and set(by_tag) == set(TAGS), "score catalog")
    for row in by_tag.values():
        check(int(row["q32_sse"])/(P*(1 << 64)) == row["mse"] and
              abs(sum(row["by_capture"])/2-row["mse"]) < 1e-15 and
              abs(sum(row["by_horizon"])/4-row["mse"]) < 1e-15 and
              0 <= row["shared_bias"] <= row["mse"] and "windows" not in row, "public scores")
    check(by_tag["persist"] == by_tag["zero"], "identity control")
    for i, tag in enumerate(SIZES):
        v = by_tag[tag]
        dec = results["gates"][tag]
        check(set(dec["compares"]) == set(BASE+SIZES[:i]), "comparison list")
        for alt, pair in dec["compares"].items():
            other = by_tag[alt]
            support = results["contrasts"][tag][alt]
            wins = sum(support["wins_per_capture"])
            h = sum(x<y for x,y in zip(v["by_horizon"],other["by_horizon"],strict=True))
            caps = sum(x<=y for x,y in zip(v["by_capture"],other["by_capture"],strict=True))
            num, den = int(v["q32_sse"]), int(other["q32_sse"])
            passed = (100*num<=99*den and caps == 2 and h >= 3 and wins > 17)
            check(pair == dict(wins=wins, horizons=h, nonworse_captures=caps,
                               relative_gain=(den-num)/den, passed=passed), "comparison")
        sensitive = v["mse"] < min(by_tag["zero"]["mse"], by_tag[tag+"_swap"]["mse"])
        check(dec["placement"] == sensitive and
              dec["passed"] == (sensitive and all(dec["compares"][k]["passed"] for k in BASE)) and
              dec["scaling"] == (all(dec["compares"][k]["passed"] for k in SIZES[:i]) if i else None),
              "gate")


def calculate(folder, rgb, pins):
    log, prediction = arrays(folder)
    models = identities(pins, log)
    source = frames(rgb)
    rules = controls(source, log, prediction)
    results = verify(folder, source, prediction)
    publication_sanity(results)
    return dict(rechecked=results, sources=models, controls=rules)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("--docs", type=Path, default=Path(DOCS))
    cli.add_argument("--repo", type=Path, help="optional public checkout at the prediction seal")
    cli.add_argument("--folder", type=Path, help="private ISSUED, RESULT and twelve npy files")
    cli.add_argument("--rgb", type=Path, help="private licensed input")
    args = cli.parse_args()
    check((args.folder is None) == (args.rgb is None), "provide both private inputs or neither")
    pins = metadata(args.docs)
    raw = read(args.docs/"CHECK.json", 40000)
    check(sha(raw) == REPORT_SHA, "audit record")
    artifact = json.loads(raw)
    publication_sanity(artifact["rechecked"])
    if args.repo:
        source = source_bindings(args.repo, pins)
        check(identities(pins,source) == artifact["sources"], "binding")
    if args.folder:
        check(calculate(args.folder,args.rgb,pins) == artifact, "recheck")
    print(json.dumps(dict(public_aggregate=True, checked_public_files=16 if args.repo else 0,
                          private_replay=bool(args.folder), report_sha256=REPORT_SHA),sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError) as exc:
        raise SystemExit("recheck rejected ("+type(exc).__name__+")") from None
