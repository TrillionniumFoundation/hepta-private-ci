"""Run the controlled local writer and independent read-only receiver. No model execution."""
from pathlib import Path
import hashlib
import json
import os
import re
import subprocess

def need(good, what):
    if not good:
        raise ValueError(what)

def sha(payload):
    return hashlib.sha256(payload).hexdigest()

def encode(obj):
    return json.dumps(obj, ensure_ascii=True, separators=(",", ":"), sort_keys=True,
                      allow_nan=False).encode()

def run_reader(exe, cwd, items, layout, pins):
    need(sha(exe.read_bytes()) == pins["binary"], "fixed local reader")
    need(not (cwd / "temporary.sqlite").exists(), "empty cache")
    ids = []
    def one(label, handoff):
        obj = {"layout": list(bytes.fromhex(layout)), "items": items, "link": handoff}
        body = encode(obj)
        need(len(body) <= 1 << 20, "bounded control input")
        with subprocess.Popen([str(exe)], cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, start_new_session=True,
                              env={"LANG":"C", "TMPDIR":str(cwd), "TMP":str(cwd), "TEMP":str(cwd),
                                   "RUST_BACKTRACE":"0"}) as child:
            ids.append(child.pid)
            try:
                reply, errors = child.communicate(body, timeout=240)
            except subprocess.TimeoutExpired:
                child.kill()
                child.communicate()
                raise ValueError(label + " supervision timeout") from None
            if child.returncode != 0 or errors:
                match = re.fullmatch(rb"validation stopped at source line ([0-9]+)\n", errors)
                line = int(match.group(1)) if match else 0
                raise ValueError(f"{label} refused rc={child.returncode} reader line={line}")
        need(0 < len(reply) < 8192, "bounded local response")
        return json.loads(reply)
    ticket = one("cache writer", None)
    need(set(ticket) == {"manifests","closure","root","contract","model"}
         and len(ticket["manifests"]) == len(items), "local bindings")
    response = one("read-only receiver", ticket)
    del ticket
    need(set(response) == {"files","direct","resident_files","names","axes","dtype_f32",
        "digest_matches","copied_bytes","f32_elements","container_bytes","segmented_tensors",
        "f32_scalar_checks","chunk_references","resident_closures","unique_chunks",
        "resident_bytes","contract_bytes","model_manifest_bytes"}
        and all(type(v) is int and v >= 0 for v in response.values()), "count-only receipt")
    need(len(set(ids)) == 2 and sha(exe.read_bytes()) == pins["binary"], "separate executions")
    need(response["files"] == response["direct"] == response["resident_files"] == len(items)
        and response["resident_closures"] == 1, "all files in one closure")
    need(response["container_bytes"] == sum(i["bytes"] for i in items)
        and response["chunk_references"] == sum((i["bytes"] + 4194303) // 4194304 for i in items),
        "file and chunk accounting")
    need(response["names"] == response["axes"] == response["dtype_f32"] ==
         response["digest_matches"] == sum(len(i["tensors"]) for i in items), "all specs")
    response["local_processes"] = 2
    return response
