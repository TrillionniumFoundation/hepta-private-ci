"""Prequential byte log loss. No text or per-byte predictions leave this process."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
SOURCES = json.loads((HERE / "byte_law_sources.json").read_bytes())
FLAGS = ["-std=c++20", "-O3", "-ffp-contract=off", "-Wall", "-Wextra", "-Werror"]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def verify():
    manifest = (HERE / "BYTE_LAW_FROZEN.sha256").read_text()
    for row in manifest.splitlines():
        digest, name = row.split("  ")
        if sha((HERE / name).read_bytes()) != digest:
            raise ValueError(f"changed file {name}")
    return sha(manifest.encode())


def urls(key, url):
    result = [url]
    if key.startswith("g") and key[1:].isdigit():
        result.append(f"https://www.gutenberg.org/files/{key[1:]}/{key[1:]}-0.txt")
    return result


def sample(raw, fmt):
    text = raw.decode("utf-8")
    if any(mark in text[:2048].lower() for mark in ("<html", "<!doctype html")):
        raise ValueError("unexpected_html")
    if fmt == "poem_paragraphs":
        rows = json.loads(text)
        raw = "\n".join(line for entry in rows for line in entry["paragraphs"]).encode("utf-8")
    elif fmt != "plain":
        raise ValueError("format")
    segment = raw[4096:4096+32768]
    if len(segment) < 8192:
        raise ValueError("short_source")
    return segment


def obtain(key, fmt, url, cache, offline):
    errors = []
    for i, candidate in enumerate(urls(key, url)):
        path = cache / f"{key}.{i}.raw"
        try:
            if path.exists():
                raw = path.read_bytes()
            elif not offline:
                raw = subprocess.check_output([
                    "curl", "--fail", "--silent", "--location", "--retry", "1",
                    "--max-time", "40", "--max-filesize", "16777216",
                    "--proto", "=https", "--proto-redir", "=https", quote(candidate, safe=":/"),
                ])
            else:
                raise FileNotFoundError()
            segment = sample(raw, fmt)
            if not path.exists():
                with path.open("xb") as f:
                    f.write(raw)
            return dict(id=key, url=candidate, source_bytes=len(raw), source_sha256=sha(raw),
                        sample_sha256=sha(segment), attempts=errors), segment
        except (ValueError, KeyError, TypeError, FileNotFoundError, subprocess.CalledProcessError) as e:
            if isinstance(e, subprocess.CalledProcessError):
                reason = f"curl_exit_{e.returncode}"
            elif type(e) is ValueError and str(e) in ("unexpected_html", "short_source", "format"):
                reason = str(e)
            else:
                reason = type(e).__name__
            errors.append([candidate, reason])
    return dict(id=key, attempts=errors), None


def compile_model(directory):
    binary = Path(directory) / "byte_law"
    subprocess.run(["g++", *FLAGS, str(HERE / "byte_law.cpp"), "-o", str(binary)], check=True)
    return binary


def aggregate(files):
    ok = [r for r in files if "arms" in r]
    if not ok:
        return dict(files=0, n=0)
    n = sum(r["n"] for r in ok)
    arms = {}
    for name in ok[0]["arms"]:
        bpb = [r["arms"][name]["bits"]/r["n"] for r in ok]
        micro = sum(r["arms"][name]["bits"] for r in ok)/n
        macro = sum(bpb)/len(bpb)
        arms[name] = dict(bits_per_byte=micro, mean_file_bpb=macro,
                          top1=sum(r["arms"][name]["correct"] for r in ok)/n,
                          primary_beats_this_files=sum(r["arms"]["share_ht"]["bits"]
                                                       < r["arms"][name]["bits"] for r in ok))
    return dict(files=len(ok), n=n, arms=arms,
                max_mass_error=max(r["max_mass_error"] for r in ok),
                ht_counts_mean_tv=sum(r["ht_counts_mean_tv"]*r["n"] for r in ok)/n,
                share_ht_mean_weights=[sum(r["share_ht_mean_weights"][i]*r["n"] for r in ok)/n
                                       for i in range(4)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--reference", type=Path, help="Verify pinned source and segment identities")
    args = parser.parse_args()
    lock = verify()
    expected = {}
    if args.reference:
        expected = {r["id"]: r for r in json.loads(args.reference.read_bytes())["files"]}
    files = []
    with tempfile.TemporaryDirectory() as folder:
        cache = args.cache or Path(folder)
        cache.mkdir(parents=True, exist_ok=True)
        binary = compile_model(folder)
        for key, fmt, url in SOURCES:
            record, segment = obtain(key, fmt, url, cache, args.offline)
            if args.reference:
                for field in ("source_sha256", "sample_sha256"):
                    if record.get(field) != expected[key].get(field):
                        raise ValueError(f"source identity mismatch {key}")
            if segment is not None:
                row = json.loads(subprocess.check_output([binary], input=segment))
                if row["n"] != len(segment):
                    raise ValueError("truncation")
                record.update(row)
            files.append(record)
    print(json.dumps(dict(frozen_sha256=lock,
                          compiler=subprocess.check_output(["g++", "-dumpfullversion"],
                                                           text=True).strip(),
                          flags=FLAGS, aggregate=aggregate(files), files=files),
                     indent=2, ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
