"""Read existing local project evidence only, without importing private source or running tests."""
import base64
import json
import re
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from preflight import (oid, sha, REF, need, LIB, SAVED, MAIN, SUPPORT, TESTS, TARGETS, INCLUDE)

AUD = "new192more/research/ndu_portfolio_audit_20261228/"
ROOTS = ("codex-rs/.config", "codex-rs/cli", "codex-rs/utils", INCLUDE[:-1])
SOURCES = ("883","185","193")


def take(row, fields):
    return {k:row[k] for k in fields.split()}


def packed(doc):
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"),allow_nan=False).encode()
    return base64.b64encode(zlib.compress(raw, 9)) + b"\n"


def gather(base):
    pins = {}

    def raw(name):
        b = (base/name).read_bytes()
        pins[name] = sha(b)
        return b

    def get(name):
        return json.loads(raw(name))

    def unpack(name, sig):
        b = zlib.decompress(base64.b64decode(raw("check158/"+name+".zb64").strip(),validate=True))
        need(sha(b)==sig,name+" digest")
        return json.loads(b)

    front = unpack("frontier", "7f1db19522193246c7a2e2cdadfc59417d20cb82d1c57e1b9a25622d8d205e1e")
    rust = unpack("rust", "e5ca5bbbe1bbd1964303db5258a0dc870dfa28fd62ce5ef8327dfcfeb1382449")
    tested = unpack("tests","474b6c5a21a6e0f46be2e7f963fb9246da01b2ca046c292d8b2a0db863500fd6")
    for blob, src in list(rust.items())+list(tested["tests"].items()):
        need(oid("blob",src.encode())==blob,"archived Rust blob")
    gate = get(AUD+"C1_GATE_RECEIPT.json")
    pub = get(AUD+"C1_PUBLICATION_RECEIPT.json")
    top = get(AUD+"ARTIFACTS_SHA256.json") if (base/AUD/"ARTIFACTS_SHA256.json").exists() else get(
        "new192/research/ndu_portfolio_audit_20261228/ARTIFACTS_SHA256.json")
    need(pub["source_gate_receipt_sha256"]==pins[AUD+"C1_GATE_RECEIPT.json"], "gate publication pin")
    measured = {}
    for name, h in MAIN.items():
        b = raw("new192more/"+name)
        need(b==rust[h].encode(), "C1 and 192 source bytes")
        measured[name] = {"bytes":len(b), "sha256":sha(b), "git_blob_sha1":oid("blob", b)}
    merged = raw("check158/combined.rs")
    need(oid("blob",merged)==SAVED, "merged lib")
    a = merged.decode().splitlines(True)
    m = rust[MAIN[LIB]].splitlines(True)
    retained = [line for line in a if line.startswith(("mod retained_selection;", "pub use retained_selection::"))]
    exported = [line for line in a if line.startswith("pub use research_joint_portfolio::")]
    need(len(retained)==6 and len(exported)==8 and len(set(exported+retained))==14, "module and exports")
    need(a[74:82]==exported and m[53:61]==exported and a.count("mod research_joint_portfolio;\n")==1,
         "known export move")
    restored = [line for line in a if line not in exported+retained]
    restored[53:53] = exported
    need(restored == m,"exact parent recovery")
    stages = {k:{"command":v["invocation"]["command"],"rc":v["result"]["exit_code"]}
              for k,v in gate["gates"].items()}
    c1 = {"measured":measured, "listed":top["c1_rust_sources"],
          "gates":stages, "resource_limits":gate["resource_limits"],
          "changes":{r["path"]:take(r,"final_bytes final_sha256 final_git_blob changed_by_fix_or_fmt "
                                        "tested_candidate_sha256") for r in gate["files"]},
          "counts":{k:v for k,v in gate["test_accounting"].items() if k!="reason_no_post_fix_test"},
          "groups":[take(g,"commit parent files source_sha256 verified_remote_main push_exit_code")
                    for g in pub["groups"]],
          "merged_lib":{"blob":oid("blob",merged),"sha256":sha(merged),"bytes":len(merged),
                        "restored_blob":oid("blob","".join(restored).encode()),
                        "research_exports":len(exported),"retained_exports":len(retained)-1}}
    published = {}
    for key,stem in zip(SOURCES,("join151","normal185","revoke193")):
        p=get(stem+"-published.json")
        published[key]=take(p,"parent ancestor dest after tree files")
    prior = get("check158/precursor.json")
    before = {k:prior.get(k) for k,h in published["883"]["files"]}
    before[LIB] = ["100644",MAIN[LIB]]
    roots = {}
    for k in ("c1","192"):
        doc=get("source197/"+REF[k][1]+".json")
        need(not doc["truncated"] and doc["sha"]==REF[k][1], "root record "+k)
        roots[k]={r["path"]:[r["mode"].lstrip("0"),r["sha"]] for r in doc["tree"]}
        need(len(roots[k])==len(doc["tree"]),"root uniqueness")
    changes=get("source197/compare.json")
    bundle = raw("source197/changes.z")
    identity = get("source197/id.json")
    need(sha(bundle)==identity["delta_sha"] and len(bundle)==identity["delta_length"], "source bundle")
    payload = json.loads(zlib.decompress(bundle))
    need(len(payload)==len(changes["files"])==133, "133 changed files")
    for row in changes["files"]:
        name,h,kind = row["filename"],row["sha"],row["status"]
        status, blob, text = payload[name]
        need(kind==status and h==blob==oid("blob",base64.b64decode(text,validate=True)), "payload identity")
    dirs = {r:{} for r in ROOTS}
    for line in raw("../audit/hepta_tree_meta.tsv").decode().splitlines():
        mode,kind,h,size,path = line.split("\t",4)
        if kind=="blob":
            for prefix in ROOTS:
                if path.startswith(prefix+"/"):
                    dirs[prefix][path[len(prefix)+1:]]=[mode,h]
    recipe = get("../stage11/agentd_recipe/sources.json")
    agents = raw("../x-cache/h7/AGENTS.md")
    guide = agents.decode().splitlines()
    need("just test" in guide[65] and "Do not re-run tests after running" in guide[69], "instructions")
    need(oid("blob",agents)==recipe["source_refs"]["AGENTS.md"]["blob"], "AGENTS anchor")
    cases = get("check158/cases158.json")
    native = get("check158/native.json")
    need(pins["check158/native.json"]=="7f3522ab0ba298727349b656e67a52cdbd183a173607f8a1f51ba9eaf1d709e7"
         and pins["check158/cases158.json"]==native["cases_sha256"], "native excerpt pins")
    for path, (blob, digest, size) in native["sources"].items():
        src=tested["tests"][blob].encode()
        need(sha(src)==digest and len(src)==size, "historical test source")
    for name,(path,line) in native["cases"].items():
        rows=tested["tests"][native["sources"][path][0]].splitlines()
        need(rows[line-2].strip()=="#[test]" and re.match(
            r"\s*fn\s+"+re.escape(name.split("::")[-1])+r"\s*\(",rows[line-1]), "source selector")
    runlogs = []
    recorded = [json.loads(line) for line in native["tasks_prefix"].splitlines()]
    for r,obs,c in zip(recorded, native["receipts"], cases,strict=True):
        need(r==c["record"] and r["sha256"]==obs["full_sha256"] and
             obs["suffix_bytes"]==len(c["log"].encode())==r["bytes"]-obs["prefix_bytes"], "log binding")
        runlogs.append(take(c, "cases log log_sha256 record"))
    return {"schema":1, "roots":roots,"c1":c1, "frontier":front,"published":published,
            "before":before, "main_head":get("mains197.json")["heads"][1][1],
            "comparison":changes,"helper_trees":dirs,"recipe":take(recipe,"commit source_refs"),
            "historical":{"sources":native["sources"], "cases":native["cases"],"logs":runlogs,
                          "locks":native["locks"],"root":native["tree"]}, "file_pins":pins}


if __name__=="__main__":
    base = Path(sys.argv[1]) if len(sys.argv)>1 else HERE.parent
    sys.stdout.buffer.write(packed(gather(base)))
