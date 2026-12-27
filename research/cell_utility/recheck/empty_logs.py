"""Classify the ten empty .json paths in the integration delta without treating them as JSON."""
from hashlib import sha256
import json
import subprocess as sp
import sys
from .verify import require

BASE = "d8dd6114516b19fc588d619c052622e6a004b8d7"
TIP = "daa2c6ab73f9d89bf11d73fccb08154979c9ac23"
EMPTY = b"e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def audit(trees,objects):
    def git(root,*args):
        return sp.check_output(["git","--no-lazy-fetch","-C",root,*args])
    def raw(name):
        oid = git(trees,"rev-parse",TIP+":"+name).decode().strip()
        return git(objects,"cat-file","blob",oid)
    def load(path):
        return json.loads(raw(path))
    changes = git(trees,"diff-tree","--no-renames","--no-commit-id","--raw","--no-abbrev",
                  "-z","-r",BASE,TIP).split(b"\0")
    empty = {k.decode() for s,k in zip(changes[:-1:2],changes[1::2],strict=True)
             if s.split()[3]==EMPTY and k.endswith(b".json")}
    require(len(empty)==10 and all(raw(p)==b"" for p in empty),"empty")
    campaigns = {}
    for folder in ("revocation","development/working-tree-campaign"):
        root = "qualification/memory-cell-mem7/run-001/"+folder+"/"
        report = load(root+"REPORT.json")
        require(report["status"]=="PASS" and report["passed_scenarios"]==report["planned_scenarios"]==14
                and report["scientific_acceptance"]=="HOLD" and not report["production_adoption"]
                and not report["independent_trust_domain"],"report")
        sizes = []
        for op,m in zip(("learn","update","revoke"),report["mutations"],strict=True):
            proc = load(root+op+".process.json")
            require(m["phase"]==op and all(m[k]==v for k,v in proc.items()) and
                    m["returncode"]==0 and m["writer_exited_before_readers"],"run")
            stdout = op+".stdout.json"
            require(m["stdout"]==dict(path=stdout,bytes=0,sha256=sha256(b"").hexdigest()),"output")
            empty.remove(root+stdout)
            label = op+".response.json"
            data = raw(root+label)
            require(m["response"]==dict(path=label,bytes=len(data),
                                      sha256=sha256(data).hexdigest()),"response")
            item = json.loads(data)
            require(item["phase"]==op and item["pid"]==m["pid"],"phase")
            if op=="revoke":
                require(item["operation"]["status"]=="revoked","revoked")
            sizes.append(len(item["records"]))
        require(sizes==[4,3,0],"counts")
        campaigns[folder] = dict(response_count=3,records=sizes,stdout_json=0,scenarios=14,
                                 adoption=False,scientific="HOLD")
    root = "qualification/cell-owner-context-20261107/raw/"
    def record(key):
        return load(root+key+".json")
    rejected = ["shm/context-native-dev-small-"+k+".result.json"
                for k in ("after-incremental-cleanup","retry")]
    rejected += ["workspace/prepare-local-helper.result"+k+".json" for k in ("","-backup")]
    require(empty=={root+p for p in rejected},"unaccounted")
    helper = record("shm/prepare-local-helper.failure-observation")
    retry = record("shm/context-native-dev-small-retry.observation")
    require(helper["tests_executed"]==retry["native_tests_executed"]==0
            and helper["wrapper_exit_code"]==retry["wrapper_exit_code"]==1,"failed runs")
    cleanup = record("workspace/context-native-dev-small-after-incremental-cleanup.result-backup")
    require(cleanup["exit_code"]==101 and cleanup["result_write_error"],"backup")
    later = [record(p+".result")["exit_code"] for p in ("shm/prepare-local-helper-retry1",
             "workspace/context-native-dev-small-relocated","workspace/context-native-dev-small-noincremental-serial")]
    require(later==[0,101,0],"distinct attempts")
    return dict(tip=TIP,campaigns=campaigns,ignored_empty_context=rejected,later_separate_exits=later,
                new_test_executions=0)


if __name__=="__main__":
    print(json.dumps(audit(*sys.argv[1:]),indent=2,sort_keys=True))
