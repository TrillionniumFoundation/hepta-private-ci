"""Reconstruct local Git tree witnesses and existing C1 runs without any source execution."""
import argparse
import base64
import json
import re
import sys
import zlib
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from preflight import (tree, root, need, sha, LIB, SAVED, REF, TRACKED, MAIN, JOINT,
                       LOCKS, CRATES, COMMAND, DRIVER, TARGETS, SUPPORT)
from capture import packed, gather, ROOTS
WITNESS = "a7304c5ecc71884c95c8dbb7f2f0bb2d1a552592c112fa1a5846a44b256f8952"
MATRIX = (("agent-portfolio",2,"research_joint_portfolio",7,281),
          ("agent-retain",2,"retained_selection",4,284),
          ("bellman",1,"joint_",22,43),
          ("ndu",0,"modality_portfolio",6,153))


def load(b):
    return json.loads(zlib.decompress(base64.b64decode(b.strip(),validate=True)))


def lookup(nodes,path):
    p=Path(path)
    return nodes[str(p.parent)].get(p.name)


def edits(nodes,changes):
    output={k:dict(v) for k,v in nodes.items()}
    for name,pin in changes.items():
        p=Path(name)
        for ancestor in p.parents:
            output.setdefault(str(ancestor),{})
        parent=output[str(p.parent)]
        if pin is None:
            del parent[p.name]
        else:
            parent[p.name]=pin
    for d in sorted(list(output),key=lambda n:-len(Path(n).parts)):
        if d==".":
            return output
        row=output[d]
        p=Path(d)
        parent=output[str(p.parent)]
        if row:
            parent[p.name]=["40000",tree(row)]
        else:
            parent.pop(p.name,None)
            del output[d]
    raise ValueError("root missing")


def replace_top(nodes,source,changed):
    result={k:dict(v) for k,v in nodes.items() if k.split("/")[0] not in changed}
    for d in changed:
        result["."][d]=source[d]
    return result


def subroot(entries):
    nodes={".":{}}
    for path,value in entries.items():
        p=Path(path)
        for d in p.parents:
            nodes.setdefault(str(d),{})
        nodes[str(p.parent)][p.name]=value
    return root(nodes)


def reconstruct(v):
    need(v["schema"]==1 and v["main_head"]==REF["192"][0],"current head")
    roots=v["roots"]
    need(all(tree(row)==REF[tag][1] and len(row)==56 for tag,row in roots.items()),"main root objects")
    changed={k for k in set(roots["c1"])|set(roots["192"]) if roots["c1"].get(k)!=roots["192"].get(k)}
    need(changed=={"experiments","research","tools"},"no Rust change on main")
    comp=v["comparison"]
    need((comp["source"],comp["target"],comp["tree"],comp["base"],comp["status"])==
         (REF["883"][0],*REF["192"],REF["c1"][0],"diverged"),"comparison endpoints")
    need(Counter(e["status"] for e in comp["files"])=={"added":130,"modified":3}
         and len({e["filename"] for e in comp["files"]})==133
         and all(e["filename"].split("/")[0] in changed for e in comp["files"]),"non-code overlay")
    nodes={"883":v["frontier"]}
    need(len(nodes["883"])==47 and sum(len(k) for k in nodes["883"].values())==1513,"directory coverage")
    need(root(nodes["883"],True)==REF["883"][1],"starting root")
    parent="c1"
    for tag,n in (("883",97),("185",1),("193",2)):
        p=v["published"][tag]
        need((p["parent"],p["ancestor"])==REF[parent] and (p["dest"],p["tree"])==REF[tag]
             and p["after"]==p["dest"],"published identity "+tag)
        delta={k:["100644",h] for k,h in p["files"]}
        need(len(delta)==len(p["files"])==n and all(k.split("/")[0] not in changed for k in delta),
             "private changes "+tag)
        if tag=="883":
            before=v["before"]
            need(set(before)==set(delta) and sum(z is None for z in before.values())==49,
                 "preimages")
            nodes["c1"]=edits(nodes[tag],before)
            need(nodes["c1"]["."]==roots["c1"],"C1 top-level preimage")
            need(edits(nodes["c1"],delta)==nodes["883"],"reapply private branch")
        else:
            need(not set(delta).intersection(MAIN) and
                 all(k.startswith("codex-rs/hepta-agentd/tests/") for k in delta), "tests only")
            nodes[tag]=edits(nodes[parent],delta)
        need(all(lookup(nodes[tag],k)==val for k,val in delta.items()),"all published leaves")
        parent=tag
    for key in changed:
        need(nodes["193"]["."][key]==roots["c1"][key],"overlay precondition")
    nodes["192"]=replace_top(nodes["c1"],roots["192"],changed)
    nodes["197"]=replace_top(nodes["193"],roots["192"],changed)
    need(TRACKED["c1"]+49==TRACKED["883"]==TRACKED["185"]==TRACKED["193"]==22708,
         "joint leaf counts")
    need(TRACKED["c1"]+130==TRACKED["192"] and TRACKED["193"]+130==TRACKED["197"],
         "new leaf counts")
    for tag,branch in nodes.items():
        need(root(branch,True)==REF[tag][1],"reconstructed tree "+tag)
        for path,blob in MAIN.items():
            want=SAVED if path==LIB and tag in JOINT else blob
            need(lookup(branch,path)==["100644",want],"C1 leaf "+path)
        for path in ROOTS:
            need(lookup(branch,path)==["40000",subroot(v["helper_trees"][path])],
                 "prerequisite subtree "+path)
    return nodes


def c1(v,nodes):
    record=v["c1"]
    measured=record["measured"]
    need(record["listed"]==measured and {k:x["git_blob_sha1"] for k,x in measured.items()}==MAIN,
         "nine current files")
    need([len(g["files"]) for g in record["groups"]]==[6,3],"publication groups")
    checked={}
    for g in record["groups"]:
        need(g["push_exit_code"]==0 and g["verified_remote_main"]==g["commit"] and
             set(g["files"])==set(g["source_sha256"]),"source publication group")
        checked.update(g["source_sha256"])
    a,b=record["groups"]
    need(a["commit"]==b["parent"] and b["commit"]==REF["c1"][0] and
         set(checked)==set(record["changes"])==set(MAIN),"publication chain")
    table=[]
    for path,pin in measured.items():
        row=record["changes"][path]
        need(pin["bytes"]==row["final_bytes"] and pin["sha256"]==row["final_sha256"]==checked[path]
             and pin["git_blob_sha1"]==row["final_git_blob"],"final pin "+path)
        change=row["tested_candidate_sha256"]!=pin["sha256"]
        need(change==row["changed_by_fix_or_fmt"],"pre-fix test pin")
        table.append({"path":path, "publication_and_192":MAIN[path],
                      "joint_883_185_193_197":lookup(nodes["883"],path)[1],
                      "changed_after_c1_test":change})
    need(sum(t["changed_after_c1_test"] for t in table)==6 and
         sum(t["publication_and_192"]==t["joint_883_185_193_197"] for t in table)==8,"comparison counts")
    merged=record["merged_lib"]
    need((merged["blob"],merged["restored_blob"],merged["research_exports"],merged["retained_exports"])
         ==(SAVED,MAIN[LIB],8,5),"exact parent recovery")
    gates=record["gates"]
    need({k:x["rc"] for k,x in gates.items()}==
         {"tests":101,"tests2":100,"fixture-build":0,"tests3":0,"fix":0,"fmt":0},"gate results")
    need(gates["tests"]["command"]==gates["tests2"]["command"]==COMMAND and
         gates["tests3"]["command"]==DRIVER and
         gates["fixture-build"]["command"]=="cargo build --locked -p codex-cli --bin codex".split(),
         "original commands")
    counts=record["counts"]
    need(counts=={"full_scoped_run":{"run":553,"passed":550,"failed_missing_codex_fixture":3,"skipped":6},
          "single_all_green_invocation":False,
          "targeted_rerun_after_fixture_build":{"run":3,"passed":3,"skipped":0,"failed":0},
          "tests_rerun_after_fix_and_fmt":False,"unique_unskipped_tests_with_passing_result_after_prerequisite":553},
          "receipt accounting")
    return {"nine_files":table,"merged":merged,"scope_receipt":counts,"original_gate":gates,
            "recorded_resource_limits":record["resource_limits"]}


def old_commands(v,nodes):
    x=v["historical"]
    need(x["root"]==REF["883"][1] and x["locks"]==LOCKS,"historical root")
    need(len(x["sources"])==8 and len(x["cases"])==39,"module roster")
    for path,entry in x["sources"].items():
        for tag in JOINT:
            need(lookup(nodes[tag],path)==["100644",entry[0]],"joint source "+path)
    result=[]
    for (key,pkg,label,n,filtered),z in zip(MATRIX,x["logs"],strict=True):
        r=z["record"]
        command=["cargo","+1.96.0","test","--locked","--offline","-j","2","--lib",
                 "-p",CRATES[pkg],label,"--","--test-threads=1"]
        need(r["argv"]==command and r["rc"]==0 and r["task"]==key,"historical selector")
        names=z["cases"]
        prefix = "codex-rs/" + CRATES[pkg].removeprefix("codex-") + "/"
        need(len(names)==n and sorted(names)==sorted(s for s,(path,_) in x["cases"].items()
            if path.startswith(prefix) and label in s),"case selection")
        excerpt=z["log"]
        pattern="running %d tests\n"%n+"".join("test "+name+" ... ok\n" for name in names)
        pattern+=f"\ntest result: ok. {n} passed; 0 failed; 0 ignored; 0 measured; {filtered} filtered out; finished in "
        need(sha(excerpt.encode())==z["log_sha256"] and re.fullmatch(
             re.escape(pattern)+r"[0-9]+\.[0-9]+s\n\n",excerpt),"all native outcomes")
        result.append({"command_in_record":command,"passed":n,"filtered":filtered,"rc":r["rc"],
                       "proposed_nextest_filter":["just","test","--locked","-p",CRATES[pkg],"--lib",label],
                       "identities":names})
    need(sum(item["passed"] for item in result)==39,"historical pass count")
    need(Counter(n.split("::",1)[0] for n in x["cases"])["dataset_bound"]==1,"joint_ name overlap")
    return result


def dependencies(v,nodes):
    prior=v["recipe"]["source_refs"]
    aux={}
    for d,entries in v["helper_trees"].items():
        for path,row in entries.items():
            aux[d+"/"+path]=row
    refs={}
    for name,s in prior.items():
        source=aux.get(name)
        main=(source or lookup(nodes["192"],name))[1]
        joint=(source or lookup(nodes["197"],name))[1]
        refs[name]={"older_recipe_blob":s["blob"],"main":main,"joint":joint}
    for path in ("AGENTS.md","justfile","scripts/run-nextest.py","codex-rs/cli/Cargo.toml",
                 "codex-rs/utils/cargo-bin/src/lib.rs"):
        need(len(set(refs[path].values()))==1,"recipe prerequisite "+path)
    need(len(v["helper_trees"]["docs/modules"])==114,"docs input")
    need(refs[SUPPORT]["older_recipe_blob"]!=refs[SUPPORT]["joint"],"helper revision boundary")
    return {"recipe_commit":v["recipe"]["commit"],"identities":refs,
            "subtree_counts":{k:len(x) for k,x in v["helper_trees"].items()},
            "nextest_config_blob":aux["codex-rs/.config/nextest.toml"][1],
            "joint_locks":LOCKS}


def verify(v):
    nodes=reconstruct(v)
    tags={}
    for k,(commit,h) in REF.items():
        tags[k]={"commit":commit,"tree":h,"codex_rs_tree":nodes[k]["."]["codex-rs"][1],
                 "expected_tracked":TRACKED[k],"matching_c1_blobs":sum(
                     lookup(nodes[k],path)[1]==pin for path,pin in MAIN.items())}
    return {"schema":1,"versions":tags,"c1":c1(v,nodes),"existing_883_tests":old_commands(v,nodes),
            "prerequisites":dependencies(v,nodes),"new_test_runs_here":0,"production_activation":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    archive=(HERE/"proof.zb64").read_bytes()
    need(sha(archive)==WITNESS,"receipt identity")
    v=load(archive)
    if args.source:
        need(gather(args.source)==v,"source vs projection")
    b=(json.dumps(verify(v),sort_keys=True,indent=1)+"\n").encode()
    if args.check:
        need(b==(HERE/"scope.json").read_bytes(),"scope result")
        print("OK",sha(b))
    else:
        sys.stdout.buffer.write(b)


if __name__=="__main__":
    main()
