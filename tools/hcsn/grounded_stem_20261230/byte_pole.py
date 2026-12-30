"""Isolate one coupling term. Run only on the locked second list, from empty state."""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile

if __package__:
    from . import byte_law_eval as base
else:
    import byte_law_eval as base


HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "byte_pole_sources.json").read_bytes())
RENAMES = {"ht": "matched", "ema": "ema_half", "share_ht": "share_matched",
           "share_ema": "share_ema_half"}
BASE = "78124c783e24edb8e9e672ff54110bfad7353f608797be2d2312f38a17dd46e0"


def verify():
    if base.verify() != BASE:
        raise ValueError("base changed")
    lock = (HERE / "BYTE_POLE_FROZEN.sha256").read_bytes()
    for line in lock.decode().splitlines():
        digest, name = line.split("  ")
        if base.sha((HERE / name).read_bytes()) != digest:
            raise ValueError(f"changed source {name}")
    return base.sha(lock)


def source():
    """Keep all contexts, timing, state evolution, checks and merging code common."""
    text = (HERE / "byte_law.cpp").read_text()
    edits = [
        ("double a=.5, b=.5, fast=.5, slow=.5;",
         "double a=.5, b=.5, fast=.5;\n"
         "    double matched=(.5-weights::equilibrium[0])/"
         "(weights::equilibrium[1]-weights::equilibrium[0]);"),
        ("slow=std::exp(-1./64)*slow+(1-std::exp(-1./64))*r;",
         "matched=decay_b[0]*matched+(1-decay_b[0])*r;"),
        ("esc[TH]=.8*esc[Q]+.2*g.th();", "esc[TH]=.9*esc[Q]+.1*g.th();"),
        ("esc[HT]=.7*esc[Q]+.1*g.h()+.2*g.th();",
         "esc[HT]=.9*esc[Q]+.1*std::clamp(g.matched,0.,1.);"),
        ("esc[EMA]=.7*esc[Q]+.1*g.fast+.2*g.slow;", "esc[EMA]=.9*esc[Q]+.1*g.fast;"),
        ("m.p[HT][i]-m.p[Q][i]", "m.p[H][i]-m.p[HT][i]"),
        ("m.mix[0].weight[j]", "m.mix[S_H-first].weight[j]"),
    ]
    for old, new in edits:
        if text.count(old) != 1:
            raise ValueError(f"source anchor {old}")
        text = text.replace(old, new)
    return text


def compile_model(directory):
    target = Path(directory) / "matched.cpp"
    target.write_text(source())
    binary = Path(directory) / "matched"
    subprocess.run(["g++", *base.FLAGS, "-I", str(HERE), str(target), "-o", str(binary)], check=True)
    return binary


def run(binary, segment):
    data = json.loads(subprocess.check_output([binary], input=segment))
    if data["n"] != len(segment):
        raise ValueError("truncation")
    data["h_matched_mean_tv"] = data.pop("ht_counts_mean_tv")
    data["share_h_mean_weights"] = data.pop("share_ht_mean_weights")
    data["arms"] = {RENAMES.get(k, k): v for k, v in data["arms"].items()}
    data["matched_minus_h_bits"] = data["arms"]["matched"]["bits"] - data["arms"]["h"]["bits"]
    return data


def aggregate(files):
    ok = [f for f in files if "arms" in f]
    if not ok:
        return dict(files=0, n=0)
    n = sum(f["n"] for f in ok)
    arms = {}
    for key in ok[0]["arms"]:
        arms[key] = dict(
            bits_per_byte=sum(f["arms"][key]["bits"] for f in ok)/n,
            mean_file_bpb=sum(f["arms"][key]["bits"]/f["n"] for f in ok)/len(ok),
            top1=sum(f["arms"][key]["correct"] for f in ok)/n,
            h_beats_this_files=sum(f["arms"]["h"]["bits"] < f["arms"][key]["bits"] for f in ok),
        )
    gain = sum(f["matched_minus_h_bits"] for f in ok)
    full = len(ok) == len(SOURCES) == 8
    return dict(files=len(ok), n=n, arms=arms,
                max_mass_error=max(f["max_mass_error"] for f in ok),
                h_matched_mean_tv=sum(f["h_matched_mean_tv"]*f["n"] for f in ok)/n,
                matched_minus_h_bits=gain, matched_minus_h_bpb=gain/n,
                preregistered_pass=(gain/n >= .001 and arms["matched"]["h_beats_this_files"] >= 7)
                if full else None)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    frozen = verify()
    records = []
    if args.reference:
        expected = {r["id"]: r for r in json.loads(args.reference.read_bytes())["files"]}
    with tempfile.TemporaryDirectory() as folder:
        cache = args.cache or Path(folder)
        cache.mkdir(parents=True, exist_ok=True)
        binary = compile_model(folder)
        for key, fmt, link in SOURCES:
            row, segment = base.obtain(key, fmt, link, cache, args.offline)
            if args.reference:
                for field in ("source_sha256", "sample_sha256"):
                    if row.get(field) != expected[key].get(field):
                        raise ValueError(f"source identity mismatch {key}")
            if segment is not None:
                row.update(run(binary, segment))
            records.append(row)
    report = dict(frozen_sha256=frozen, base_sha256=BASE, cpp_sha256=base.sha(source().encode()),
                  compiler=subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
                  flags=base.FLAGS, aggregate=aggregate(records), files=records)
    print(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
