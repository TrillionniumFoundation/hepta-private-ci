"""After-only original-byte/shape collection. No feature arithmetic or world decode."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import time

ROOT = Path(__file__).resolve().parent


def need(ok, message):
    if not ok:
        raise ValueError(message)


def read(path, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= cap, "bounded original file")
        parts, left = [], before.st_size
        while left:
            raw = os.read(fd, min(left, 65536)); need(bool(raw), "complete original read")
            parts.append(raw); left -= len(raw)
        need(not os.read(fd, 1), "original did not grow")
        after = os.fstat(fd)
        need((before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns) ==
             (after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns), "stable original")
        return b"".join(parts)
    finally:
        os.close(fd)


def pin(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def stop(signum, frame):
    raise TimeoutError("bounded after-only byte collection")


def main():
    cpu, wall = time.process_time_ns(), time.monotonic_ns()
    resource.setrlimit(resource.RLIMIT_CPU, (3,4))
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20, 128 << 20))
    signal.signal(signal.SIGXCPU,stop); signal.signal(signal.SIGALRM,stop); signal.alarm(8)
    actual, originals = ROOT/"actual", []
    def obj(name, cap=1 << 20):
        raw=read(actual/name,cap); originals.append({"name":name,**pin(raw)})
        return json.loads(raw)
    request_raw=read(ROOT/"REQUEST_FROZEN.json",1 << 16); request=json.loads(request_raw)
    result,terminal,index,intent,start = (obj(n) for n in
        ("RESULT.json","TERMINAL.json","INDEX.json","INTENT.json","RUNTIME_START.json"))
    need(result["completed"] is True and result["error"] is None and terminal["exit_code"] == 0,
         "actual complete terminal")
    need(terminal["result"]==pin(read(actual/"RESULT.json",1 << 16))
         and result["index"]==terminal["index"]==pin(read(actual/"INDEX.json",1 << 16)),
         "terminal-to-original result/index binding")
    need(all(v["request"]==pin(request_raw) for v in (result,terminal,intent))
         and all(v["identity"]==result["identity"] for v in (terminal,intent,start)),
         "actual request and owned process cross-binding")
    expected=["WORLD_%03d_TAPS.json"%i for i in range(177)]+["FULL_TAP_SUMMARY.json"]
    need(index["complete"] is True and index["expected_files"]==index["complete_files"]==178
         and index["attempted_names"]==expected and [x["name"] for x in index["entries"]]==expected,
         "complete fixed original index")
    rows,total,words=0,0,0
    summary=None
    for ordinal,item in enumerate(index["entries"]):
        raw=read(actual/item["name"],4 << 20)
        need(pin(raw)=={k:item[k] for k in ("bytes","sha256")},"original data byte identity")
        total+=len(raw); need(total<=32 << 20,"aggregate fixed output")
        value=json.loads(raw)
        if ordinal < 177:
            need(value["ordinal"]==ordinal and value["features_exclude_raw_laws_and_targets"] is True,
                 "per-world fixed shape")
            states=[row["state"] for row in value["rows"]]
            need(states==sorted(set(states)) and all(type(s) is int and s>=0 for s in states)
                 and all(len(row["features_exact"])==5 and all(type(v) is str for v in row["features_exact"])
                         for row in value["rows"]), "saved strings only; no rational evaluation")
            need(len(value["public_words"])==7 and all(type(w) is str and len(w)==16
                 and set(w)<=set("0123456789abcdef") for w in value["public_words"]),"saved public word shape")
            rows+=len(states); words+=len(value["public_words"])
        else:
            summary=value
        originals.append(dict(item))
    need(total==index["complete_bytes"] and rows==10740 and words==1239
         and summary==result["summary"], "complete returned counts and summary")
    counts=summary["counts"]
    need(counts["worlds"]==177 and counts["states"]==rows and counts["tap_values"]==5*rows
         and counts["public_words"]==words and counts["group_feature_equalities"]==14930,
         "fixed recorded diagnostic counts")
    need(sum(counts[k] for k in ("public_word_lifts","remaining","age","completion","broken_zero",
             "schedule_initial","schedule_additions","latency_products"))==counts["exact_operations"]==81790,
         "saved counter addition only")
    journal=read(actual/"EVENTS.jsonl",2 << 20)
    events=[json.loads(line) for line in journal.splitlines()]
    need(len(events)==result["events_recorded"] and [e["event"] for e in events]==list(range(1,len(events)+1))
         and [e["ordinal"] for e in events if e["phase"]=="world"]==list(range(177)),
         "complete world progress journal")
    originals.append({"name":"EVENTS.jsonl",**pin(journal)})
    launch,completion=obj("TOOL_LAUNCH.json"),obj("TOOL_COMPLETION.json")
    outer=json.loads(completion["output"])
    need(completion["exit_code"]==0 and outer["completed"] is True and outer["complete_files"]==178
         and outer["result"]==terminal["result"] and outer["error_type"] is None,
         "actual unique outer completion")
    record={"schema":"q147-v82-after-only-original-collection-v1","request":pin(request_raw),
            "result":terminal["result"],"scientific_data_files":178,"scientific_data_bytes":total,
            "saved_row_shapes":rows,"saved_public_word_shapes":words,"all_indexed_original_bytes_match":True,
            "saved_count_addition_matches":True,"new_feature_or_Fraction_calculations":0,
            "new_world_input_decodes":0,"new_model_or_LP_or_rank_calls":0,
            "originals":originals,"cpu_seconds":(time.process_time_ns()-cpu)/1e9,
            "wall_seconds":(time.monotonic_ns()-wall)/1e9,
            "max_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    raw=(json.dumps(record,sort_keys=True,indent=2)+"\n").encode()
    path=ROOT/"AFTER_ONLY_COLLECTION.json"
    with path.open("xb") as out:
        out.write(raw); out.flush(); os.fsync(out.fileno())
    print(json.dumps({"collected":True,"data_files":178,"data_bytes":total,
                      "collection":pin(raw)}),flush=True)


if __name__=="__main__":
    main()
