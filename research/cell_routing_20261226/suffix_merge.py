"""Reconcile the three increment streams. Counts can disclose text. Treat them as data."""
from collections import Counter
from pathlib import Path
import json
import sys
import time
import zlib

from suffix_inputs import LANG, HELD, SIZES, ARCHIVE, check, body, sha
from suffix_train import EOS, ORDER, pack, stream, unpack


def direct(rows):
    # Enumerate slices independently of the sender's rolling state.
    result = Counter()
    for line in rows:
        for j,y in enumerate(line+bytes([EOS])):
            for start in range(max(0,j-ORDER),j+1):
                v = 1
                for x in line[start:j]:
                    v = v*32+x
                result[v*32+y] += 1
    return result


def catalog(path):
    raw = Path(path).read_bytes()
    manifest = json.loads(raw)
    check(body(manifest)==raw and manifest["meaning"]=="suffix-stream-v1" and
          manifest["depth"]==ORDER and manifest["symbols"]==EOS+1 and
          manifest["archive"]==ARCHIVE and manifest["held"]==list(HELD) and
          manifest["sizes"]==list(SIZES) and manifest["train_rows"]==SIZES[-1] and
          set(manifest["streams"])==set(LANG),"catalog")
    return manifest


def increment(data,record):
    check(sha(data)==record["packet"] and len(data)==record["sent_bytes"],"transmission")
    inflater = zlib.decompressobj()
    raw = inflater.decompress(data,record["raw_bytes"]+1)
    check(inflater.eof and not inflater.unused_data and len(raw)==record["raw_bytes"] and
          sha(raw)==record["raw_sha256"],"increment body")
    delta = unpack(raw)
    check(pack(delta)==raw and sum(delta.values())==record["increments"],"count")
    return delta


def collect(manifest,arrivals,inputs=None):
    check(tuple(arrivals)==LANG,"one ordered report per source")
    cursor = {lang:0 for lang in LANG}
    counts = {lang:Counter() for lang in LANG}
    streams = {}
    for lang,(report,data) in arrivals.items():
        check(report["input_manifest"]==sha(body(manifest)) and report["name"]==lang and
              report["stream"]==manifest["streams"][lang]["sha256"] and
              [r["limit"] for r in report["records"]]==manifest["sizes"] and
              report["total_bytes"]==len(data)==sum(r["sent_bytes"] for r in report["records"])
              and sha(data)==report["digest"],"incoming blocks")
        if inputs is not None:
            streams[lang] = stream((inputs/(lang+".train")).read_bytes(),manifest,lang)
    last = 0
    for stage,n in enumerate(manifest["sizes"]):
        for lang,(report,data) in arrivals.items():
            record = report["records"][stage]
            end = cursor[lang]+record["sent_bytes"]
            delta = increment(data[cursor[lang]:end],record)
            cursor[lang] = end
            if inputs is not None:
                check(delta==direct(streams[lang][last:n]),"local recount")
            counts[lang].update(delta)
            check(len(counts[lang])==record["active"] and
                  sha(pack(counts[lang]))==record["state"] and
                  counts[lang][32+EOS]==n and
                  sum(counts[lang][32+c] for c in range(EOS+1))==record["events"],
                  "cumulative state")
        last = n
        # Consumer must finish this step before requesting the next one.
        yield n,counts


def arrivals_from(paths):
    check(len(paths)==len(LANG),"source count")
    return {lang:(json.loads((Path(p)/"report.json").read_bytes()),(Path(p)/"blocks").read_bytes())
            for lang,p in zip(LANG,paths)}


def merge(sources):
    all_counts = Counter()
    for c in sources:
        all_counts.update(c)
    return all_counts


def audit(folder,*paths):
    root = Path(folder)
    manifest = catalog(root/"suffix_inputs.json")
    arrivals = arrivals_from(paths)
    reports = [r for r,d in arrivals.values()]
    overlap = min(r["end_ns"] for r in reports)-max(r["begin_ns"] for r in reports)
    levels = []
    for n,models in collect(manifest,arrivals,root):
        start = time.perf_counter_ns()
        pool = merge(models.values())
        elapsed = time.perf_counter_ns()-start
        state = pack(pool)
        levels.append(dict(n=n,entries=len(pool),bytes=len(state),state=sha(state),
                           merge_ns=elapsed,events=sum(pool[32+c] for c in range(EOS+1))))
    lines = stream((root/(LANG[0]+".train")).read_bytes(),manifest,LANG[0])
    split = merge(direct(lines[i::3]) for i in range(3))
    check(split==models[LANG[0]],"shards")
    return dict(overlap_ns=overlap,recount=len(levels)*len(models),merged=levels,
                shard_counts=[len(lines[i::3]) for i in range(3)],split_state=sha(pack(split)),
                block_bytes=sum(r["total_bytes"] for r in reports))


if __name__=="__main__":
    sys.stdout.buffer.write(body(audit(*sys.argv[1:])))
