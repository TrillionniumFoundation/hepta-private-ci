"""Check the renewal reference revision and distinguish two native source sets."""
import gzip,hashlib,json,re,sys
from pathlib import Path
from ..main_delta11_20261229.check import check,blob
from ..main_delta13_20261229.check import read,sources,identity
from ..main_delta15_20261229.check import HEAD as BASE
HEAD="f272135edb28beca16ba9e9846ed86a7db9ca1e4"
HERE=Path(__file__).resolve().parents[3]/"research/hcsn_main_delta16_20261229"
RISK="tools/hcsn/renewal_risk_20261229"
TYPED="research/cell_system_review_20261229/typed_update"


def inventory(root,data,prev,head,commits,paths):
    check(data["base"]==prev and data["commit"]==data["commits"][-1]==head and
          len(data["commits"])==len(set(data["commits"]))==commits,"commit list")
    check(len(data["changes"])==len({r["filename"] for r in data["changes"]})==paths,"path count")
    return sum(len(blob(root,a["filename"],a["sha"])) for a in data["changes"])


def typed(folder):
    v=read(folder/"VALIDATION_RESULT.json")
    before,after=v["source_before"],v["source_after"]
    for tag,entries in (("tested",before),("final",after)):
        name=tag+"_source_set_sha256"
        raw="".join(k+"\0"+d["sha256"]+"\n" for k,d in sorted(entries.items()))
        s=read(folder/(tag.upper()+"_SOURCE.json"))
        check(s["files"]==entries and hashlib.sha256(raw.encode()).hexdigest()==s["source_set_sha256"]==v[name],"source set")
    changed=[k for k in before if before[k]!=after[k]]
    check(changed==v["changed_by_fix_fmt"]==["codex-rs/hepta-neuron/src/cell_update_typed_journal_tests.rs"]
          and v["tested_source_unchanged"] and not v["tests_after_fix_fmt"],"timing")
    logs={}
    for entry in read(folder/"LOG_MANIFEST.json")["logs"]:
        z=folder/entry["path"]
        check(z.parent==folder and identity(z)==entry["compressed_sha256"],"gzip")
        data=gzip.decompress(z.read_bytes())
        check(len(data)==entry["public_bytes"] and hashlib.sha256(data).hexdigest()==entry["public_sha256"],"log")
        logs[z.name]=data.decode()
    log=logs["typed_update_test_stderr.log.gz"]
    count=len(re.findall(r"^\s*PASS \[",log,re.MULTILINE))
    check(len(logs)==8 and v["test_summary"]["summary_line"] in log and count==v["test_summary"]["passed"]==366
          and all(x["exit_code"]==0 for x in v["commands"]),"log entries")
    jobs=HERE.with_name("hcsn_learn_update_20261229")
    upstream=read(jobs/"JOB.json")["tree"]["upstream"]
    check(after=={"codex-rs/"+k:dict(bytes=d["length"],sha256=d["sha256"]) for k,d in upstream.items()},"rebased inputs")
    native=read(jobs/"native.json")
    check(native["all_library_tests"] and native["listed"]==355 and len(native["upstream_update"])==3,"local run")
    return dict(archived_count=count,archived_binaries=v["test_summary"]["binaries"],changed_after_test=changed,
                independent_library_cases=native["listed"],shared_final_files=len(after),logs=len(logs))


def run(root,out):
    n=inventory(root,read(HERE/"SOURCES.json"),BASE,HEAD,10,60)
    f=root/RISK
    now=read(out)
    prev=read(f/"RESULTS.local.v1.json")
    sources(f,now)
    held=now["frozen_before_sha256"]
    check(len(held)==39 and held==now["frozen_after_sha256"]==prev["frozen_before_sha256"],"closure")
    for k,v in held.items():
        check(identity(root/k)==v,k)
    p=read(f/"ORACLE_REVISION_V2.json")
    old=f/p["preserved_failed_result"]
    check(identity(old)==p["preserved_failed_result_sha256"] and identity(f/"model.py")==
          identity(old.parent/"model.py")==p["production_model_sha256"],"unchanged implementation")
    former=read(old)
    check(len(former["failures"])==4 and former["passed"]==1546 and now["all_checks_passed"] and
          now["checked"]==now["passed"]==1550 and not now["failures"],"counts")
    check(len(now["grid"])==432 and len(now["mpmath"])==72 and len(now["sequences"])==5,"domain")
    check(now["negative_control"]["excess"]>now["negative_control"]["required_excess"],"counterexample")
    return dict(head=HEAD,files=60,bytes=n,held=len(held),previous_failed=len(former["failures"]),
                checked=now["checked"],grid=432,high_precision=72,sequences=5,negative=now["negative_control"],
                value_error=max(x["value_error"] for x in now["grid"]),
                jacobian_error=max(x["jacobian_error"] for x in now["grid"]),typed=typed(root/TYPED))


if __name__=="__main__":
    print(json.dumps(run(*map(Path,sys.argv[1:])),indent=2))
