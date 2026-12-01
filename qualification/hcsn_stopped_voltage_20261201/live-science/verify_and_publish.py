"""Audit accepted scientific rounds. Publish only a completed, re-executed record."""
import argparse
import base64
from collections import Counter
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

TARGET = 72_900
MODEL_PREFIX = "bdbd181c33f2"
GENESIS = "0" * 64
REPO = "TrillionniumFoundation/hepta-private-ci"
BRANCH = "research/hcsn-stopped-voltage-telemetry-dec01"
DEST = "qualification/hcsn_stopped_voltage_20261201/live-science/terminal"
GH = "/opt/homebrew/bin/gh"
FILES = ("summary.json", "evidence.json.gz")
REQUIRED_PINS = {"scientist.py", "probes.py", "formula_lab.py", "verify_and_publish.py",
                 "_native_prices.py", "price_table.json", "flickr_r10.json.gz", "scientific_background.md"}
PROPOSAL = {"question":18, "derivation":45, "prediction":14, "falsifier":12, "change_from_prior":12}
REVIEW = {"finding":20, "explanation":40, "limitations":15, "next_question":17}


def need(test, detail):
    if not test:
        raise ValueError(detail)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def distinct_keys(pairs):
    obj = {}
    for k, v in pairs:
        need(k not in obj, f"Duplicate JSON key {k!r}")
        obj[k] = v
    return obj


def load_json(raw):
    def reject(token):
        raise ValueError(f"Non-finite JSON token {token}")
    return json.loads(raw, object_pairs_hook=distinct_keys, parse_constant=reject)


def number(v):
    return type(v) in (float, int) and math.isfinite(v)


def extract_citations(result, review):
    """Resolve rounded, indexed quotes to distinct exact measured numbers."""
    from scientist import flatten_metrics
    table = flatten_metrics(result)[:85]
    evidence = review.get("evidence")
    need(type(evidence) is list and 2 <= len(evidence) <= 4, "Expected two to four observations")
    cited = []
    used = set()
    for quote in evidence:
        need(type(quote) is dict and set(quote) == {"id","value"}, "Malformed numerical citation")
        i, val = quote["id"], quote["value"]
        need(type(i) is int and 0 <= i < len(table) and i not in used, "Unknown or repeated observation index")
        path, exact = table[i]
        need(number(val) and abs(val-exact) <= 1e-7 + 1e-4*abs(exact),
             f"Incorrect numerical quote for {path!r}: expected {exact}, found {val}")
        used.add(i)
        cited.append({"path":path,"value":exact})
    return cited


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix="."+path.name+".", delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        try:
            os.link(tmp,path)
        except FileExistsError:
            need(path.read_bytes()==data,f"Concurrent terminal output conflict at {path.name}")
    finally:
        tmp.unlink(missing_ok=True)


def checked_config(root):
    raw = (root/"config.json").read_bytes()
    c = load_json(raw)
    digest = c.get("model_digest", "")
    need(type(digest) is str and re.fullmatch(r"(?:sha256:)?[0-9a-f]{64}",digest)
         and digest.removeprefix("sha256:").startswith(MODEL_PREFIX), "Unknown model digest")
    need(c.get("model") == "qwen3:14b" and c.get("target_seconds") == TARGET,
         "Model or required work duration changed")
    pins = c.get("code_sha256")
    need(type(pins) is dict and REQUIRED_PINS <= pins.keys(), "Scientific source/data pins are incomplete")
    for name, expected in pins.items():
        relative = Path(name)
        need(not relative.is_absolute() and ".." not in relative.parts and name == relative.as_posix()
             and re.fullmatch(r"[0-9a-f]{64}",expected), f"Invalid input pin: {name}")
        source = root / relative
        need(not source.is_symlink() and source.resolve().is_relative_to(root) and source.is_file()
             and sha(source.read_bytes()) == expected, f"Pinned scientific input mismatch: {name}")
    return raw, c


def correct_strings(d, lengths, label):
    need(type(d) is dict, f"Missing {label}")
    for k,n in lengths.items():
        s = d.get(k)
        need(isinstance(s,str) and len(s.strip()) >= n, f"Missing or short {label}.{k}")


def timing(row, prior_end):
    sec, measurements = row["sec"], row["model_measurements"]
    need(type(sec) is dict and set(sec)=={"proposal","experiment","review","credited"},
         "Unexpected timing fields")
    need(all(number(v) and v>0 for v in sec.values()), "Nonpositive or invalid stage time")
    start, end = row["started_unix"], row["ended_unix"]
    need(number(start) and number(end) and 0<start<end<=time.time()+2, "Invalid round UTC timestamps")
    need(prior_end is None or start >= prior_end, "Accepted round timestamps overlap")
    total = math.fsum(sec[k] for k in ("proposal","experiment","review"))
    need(math.isclose(sec["credited"],total,rel_tol=1e-12,abs_tol=1e-8), "Wrong credited stage sum")
    walls = []
    for stage in ("proposal","review"):
        m = measurements[stage]
        need(type(m.get("eval_tokens")) is int and m["eval_tokens"]>0
             and number(m.get("wall")) and m["wall"]>0
             and sec[stage] <= m["wall"]+1e-8, f"Missing or inconsistent {stage} inference measurement")
        tok = m.get("prompt_tokens")
        need(tok is None or (type(tok) is int and tok>=0), f"Invalid {stage} prompt token count")
        walls.append(m["wall"])
    # UTC floats and monotonic clocks resolve differently at submillisecond granularity.
    need(total <= end-start+1e-5 and math.fsum(walls)+sec["experiment"] <= end-start+.002,
         "Claimed work exceeds enclosing wall interval")
    return start,end


def replay(root, records):
    """Fresh isolated interpreter; compare every numerical field by canonical result digest."""
    if not records:
        return
    job = [[r["kind"],r["params"],r["seed"],sha(canonical(r["result"]))] for r in records]
    program = r'''
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()))
from probes import run_probe
from formula_lab import run_formula
for i,(kind,params,seed,expected) in enumerate(json.load(sys.stdin)):
    result = run_formula(params,seed) if kind=="formula_lab" else run_probe(kind,params,seed)
    wire=json.dumps(result,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    if hashlib.sha256(wire).hexdigest()!=expected:
        raise ValueError(f"Replay differs at accepted record {i+1}: {kind} / {seed}")
'''
    p = subprocess.run([sys.executable,"-I","-B","-c",program,str(root)],input=canonical(job),
                       capture_output=True,check=False)
    need(p.returncode==0,"Independent numerical replay failed: "+p.stderr.decode(errors="replace")[-1800:])


def audit(root, terminal=True, rerun=True):
    """Return summary. A terminal bundle requires complete active work and deterministic replays."""
    root = Path(root).resolve()
    need(not terminal or rerun,"Terminal evidence requires numerical re-execution")
    cfg_bytes,c = checked_config(root)
    # Citation enumeration is shared with the live prompt; its actual imported
    # module must have the same bytes as the one named in this run's config.
    import scientist
    need(sha(Path(scientist.__file__).read_bytes())==c["code_sha256"]["scientist.py"],
         "Citation enumerator differs from the pinned scientist module")
    records, labels, failed, pending = [],[],[],[]
    prev, prev_end, max_gap = GENESIS,None,0.
    raw_keys,effective,questions = set(),set(),set()
    kinds = Counter()
    body_ids = []
    runs = root/"runs"
    need(runs.is_dir(),"Missing runs directory")
    for directory in sorted(runs.iterdir()):
        if not directory.is_dir():
            continue
        p, fail = directory/"record.json",directory/"failure.json"
        if not p.is_file():
            if fail.is_file():
                f = load_json(fail.read_bytes())
                need(f.get("credited")==0,"A rejected round claimed research time")
                failed.append(directory.name)
            else:
                pending.append(directory.name)
            continue
        need(re.fullmatch(r"[0-9]{6}",directory.name) and not fail.exists(),
             f"Ambiguous accepted/failed round {directory.name}")
        r = load_json(p.read_bytes())
        rid = directory.name
        try:
            need(r["schema"]==1 and type(r["schema"]) is int and r["run"]==int(rid), "Schema or round mismatch")
            need(type(r["seed"]) is int and type(r["kind"]) is str and r["kind"], "Invalid seed/kind")
            need(r["model_digest"]==c["model_digest"], "Model switched during the study")
            b = dict(r)
            stored = b.pop("sha256")
            need(sha(canonical(b))==stored and r["preceding_sha256"]==prev, "Record digest/chain failed")
            proposal,review,result,params = (r[k] for k in ("proposal","review","result","params"))
            correct_strings(proposal,PROPOSAL,"proposal")
            correct_strings(review,REVIEW,"review")
            need(proposal["kind"]==r["kind"] and type(params) is dict and
                 canonical(load_json(proposal["params_json"]))==canonical(params),"Proposal settings changed")
            need(review["verdict"] in ("supported","falsified","mixed","inconclusive"),"Unknown review verdict")
            need(type(result) is dict and result.get("ok",True) is not False, "An invalid probe was counted")
            key = sha(canonical({"kind":r["kind"],"params":params}))
            need(key==r["science_key"] and key not in raw_keys,"Invalid or repeated scientific settings")
            normalized = sha(canonical({"kind":r["kind"],"params":result.get("params",params)}))
            need(normalized not in effective,"Seed-only repeat or duplicate default-expanded settings")
            need(canonical(r["citations"])==canonical(extract_citations(result,review)),
                 "Stored paths or numerical observations differ from actual citations")
            for name, expected in (("proposal.json",proposal),("experiment.json",result)):
                file = directory/name
                need(file.is_file() and canonical(load_json(file.read_bytes()))==canonical(expected),
                     f"{name} differs from pre-review evidence")
            start,end = timing(r,prev_end)
            max_gap = max(max_gap,start-prev_end if prev_end is not None else 0.)
            prev_end,prev=end,stored
            raw_keys.add(key)
            effective.add(normalized)
            question=" ".join(proposal["question"].casefold().split())
            questions.add(question)
            kinds[r["kind"]] += 1
            records.append(r)
            labels.append(rid)
            body_ids.append(stored)
        except (ValueError,TypeError,KeyError,OverflowError) as e:
            raise ValueError(f"Accepted round {rid}: {e}") from e
    credit=math.fsum(r["sec"]["credited"] for r in records)
    span = records[-1]["ended_unix"]-records[0]["started_unix"] if records else 0.
    enough = credit>=TARGET and span>=TARGET and len(kinds)>=3 and len(questions)>=3
    if terminal:
        need(enough,"Terminal duration, distinct scientific questions or family coverage is incomplete")
    if rerun:
        replay(root,records)
    summary = {
        "schema":1,"accepted_rounds":len(records),"failed_attempts":len(failed),"pending_attempts":len(pending),
        "target_seconds":TARGET,"credited_active_seconds":credit,"enclosing_wall_seconds":span,
        "maximum_between_accepted_rounds_wall_gap_seconds":max_gap,
        "active_seconds_per_phase":{k:math.fsum(r["sec"][k] for r in records) for k in ("proposal","experiment","review")},
        "first_started_unix":records[0]["started_unix"] if records else None,
        "last_ended_unix":prev_end,"family_counts":dict(sorted(kinds.items())),
        "distinct_normalized_questions":len(questions),"distinct_effective_settings":len(effective),
        "numeric_citations":sum(len(r["citations"]) for r in records),
        "model":c["model"],"model_digest":c["model_digest"],"config_file_sha256":sha(cfg_bytes),
        "code_sha256":c["code_sha256"],"last_record_sha256":prev,
        "accepted_record_list_sha256":sha(canonical(body_ids)),"replayed_rounds":len(records) if rerun else 0,
        "terminal_requirements_met":enough,"terminal":terminal,
        "scope":"Instrumented local model proposal, deterministic numerical experiment and model review. Counts exclude idle and failed attempts. Re-execution checks numerical outputs and cited values. This is not a peer-review of the model's arguments or independent hardware attestation of recorded inference time.",
    }
    if terminal:
        wire=canonical({"schema":1,"config":c,"config_file_utf8":cfg_bytes.decode(),"accepted_directories":labels,
                        "records":records})+b"\n"
        compressed=gzip.compress(wire,compresslevel=9,mtime=0)
        compressed=compressed[:9]+b"\xff"+compressed[10:]  # Stable gzip OS byte across Python/zlib versions.
        summary.update(evidence_sha256=sha(compressed),uncompressed_evidence_sha256=sha(wire),
                       compressed_evidence_bytes=len(compressed))
        folder = root/"terminal"
        folder.mkdir(exist_ok=True)
        outputs={"evidence.json.gz":compressed,"summary.json":canonical(summary)+b"\n"}
        for name,payload in outputs.items():
            path=folder/name
            need(not path.exists() or path.read_bytes()==payload, f"Conflicting prior terminal artifact {name}")
        for name,payload in outputs.items():
            if not (folder/name).exists():
                atomic_write(folder/name,payload)
    return summary


def gh(method, endpoint, body=None):
    cmd = [GH,"api","--hostname","github.com","--method",method,endpoint]
    if body is not None:
        cmd.extend(["--input","-"])
    p = subprocess.run(cmd,input=canonical(body) if body is not None else None,
                       capture_output=True, timeout=240, check=False)
    need(p.returncode==0,f"GitHub {method} {endpoint.split('?')[0]} failed: "+p.stderr.decode(errors="replace")[-750:])
    result = load_json(p.stdout)
    need(not isinstance(result,dict) or not result.get("errors"),f"GitHub {method} {endpoint} returned an API error")
    return result


def git_blob(data):
    return hashlib.sha1(b"blob "+str(len(data)).encode()+b"\x00"+data).hexdigest()


def tree_listing(api, tree_oid):
    response = api("GET",f"repos/{REPO}/git/trees/{tree_oid}")
    need(not response.get("truncated"),"Cannot verify a truncated Git tree")
    return {entry["path"]:entry for entry in response["tree"]}


def archived_paths(api, tree_oid):
    for part in DEST.split("/"):
        entry = tree_listing(api,tree_oid).get(part)
        if entry is None:
            return {}
        need(entry["type"]=="tree",f"Terminal destination blocked by existing file {part}")
        tree_oid = entry["sha"]
    return {name:e for name,e in tree_listing(api,tree_oid).items() if name in FILES}


def _publish_payloads(files, api):
    """Atomic ref compare-and-swap, with existing path protection and idempotent readback."""
    repo = f"repos/{REPO}"
    pr = api("GET",f"{repo}/pulls/7750")
    need(pr.get("state")=="open" and pr["head"]["ref"]==BRANCH
         and pr["head"]["repo"]["full_name"]==REPO, "PR #7750 is no longer the intended open private study branch")
    repo_id = pr["head"]["repo"]["node_id"]
    ref = api("GET",f"{repo}/git/ref/heads/{BRANCH}")
    before = ref["object"]["sha"]
    need(ref["ref"]=="refs/heads/"+BRANCH and before==pr["head"]["sha"],"Branch changed during initial snapshot")
    before_tree = api("GET",f"{repo}/git/commits/{before}")["tree"]["sha"]
    expected = {name:git_blob(files[name]) for name in FILES}
    existing = archived_paths(api,before_tree)
    if existing:
        same = all(name in existing and existing[name]["type"]=="blob" and existing[name]["mode"]=="100644"
                   and existing[name]["sha"]==expected[name] for name in FILES)
        need(same,"Conflicting or partial prior terminal publication; preserving existing paths")
        return {"state":"already_present","commit":before,"branch":BRANCH}
    entries = []
    for name in FILES:
        answer=api("POST",f"{repo}/git/blobs",{"encoding":"base64","content":base64.b64encode(files[name]).decode()})
        need(answer["sha"]==expected[name],f"Git blob identity mismatch for {name}")
        entries.append({"path":DEST+"/"+name,"mode":"100644","type":"blob","sha":expected[name]})
    tree = api("POST",f"{repo}/git/trees",{"base_tree":before_tree,"tree":entries})["sha"]
    commit = api("POST",f"{repo}/git/commits",{"parents":[before],"tree":tree,
                 "message":"Archive verified terminal HCSN investigation evidence"})["sha"]
    query = """mutation($input:UpdateRefsInput!){updateRefs(input:$input){clientMutationId}}"""
    api("POST","graphql",{"query":query,"variables":{"input":{"repositoryId":repo_id,
         "refUpdates":[{"name":"refs/heads/"+BRANCH,"beforeOid":before,"afterOid":commit,"force":False}]}}})
    # A later legitimate branch advance might follow immediately. Verify the exact new
    # commit tree rather than trying to restore a ref belonging to another writer.
    observed = api("GET",f"{repo}/git/commits/{commit}")
    need([p["sha"] for p in observed["parents"]]==[before] and observed["tree"]["sha"]==tree,
         "Published commit identity differs")
    confirmed = archived_paths(api,tree)
    need(all(confirmed.get(n,{}).get("sha")==expected[n] for n in FILES),"Terminal path readback failed")
    return {"state":"published","commit":commit,"parent":before,"branch":BRANCH}


def publish_terminal(root):
    """No remote request occurs until the full evidence and active-duration checks pass."""
    root=Path(root).resolve()
    summary=audit(root,terminal=True,rerun=True)
    files={name:(root/"terminal"/name).read_bytes() for name in FILES}
    need(files["summary.json"]==canonical(summary)+b"\n" and
         sha(files["evidence.json.gz"])==summary["evidence_sha256"],"Terminal artifacts changed after audit")
    return _publish_payloads(files, gh)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root",type=Path)
    parser.add_argument("--terminal",action="store_true")
    parser.add_argument("--no-rerun",action="store_true",help="Preliminary metadata checks only")
    parser.add_argument("--publish",action="store_true",help="Re-audit and publish verified terminal artifacts")
    args=parser.parse_args()
    if args.publish and (not args.terminal or args.no_rerun):
        parser.error("--publish requires --terminal and numerical re-execution")
    result=publish_terminal(args.root) if args.publish else audit(args.root,args.terminal,not args.no_rerun)
    print(json.dumps(result,indent=2,ensure_ascii=False))
