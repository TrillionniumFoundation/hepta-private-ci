"""Read already observed Git objects, wire headers and test reports.
No fixture generation, erasure-code arithmetic, network requests or subprocesses.
"""
import argparse
from collections import Counter
import hashlib
import itertools
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from capture import (COMMIT,TREE,DOC,LOCK,TEST,PATHS,CASES,JOBS,NATIVE,
                     blob,dump,need,project,root,sha,unpack)

PACK="b17fa4d9e802720987103515b19834e292c999e55c98f68a69fe12a009277b79"
BODY="92c1143979e407791c12303142397c9e0d153e3409bd22ab61ffc1be44ef7f27"
SOURCE="bda87fc3ae4800903a03c4037f2310ea4c73625404a25b08719d3a55be1b9329"
CLOUD="09d4e00f7bd758993a656e4274ac4b13dd1f40e69a66c5b2c1084a7c1b02bb08"
SHAPES={2:[[0,1],[2,3],[4,5]],4:[[0,1,2,3],[0,1,4,5],[2,3,4,5]]}
ORDER="""                    // Preserve the observed transfer order above. The decoder takes
                    // unique rows in increasing index order.
                    parts.sort_by_key(CellRs46ShardV1::index);
"""
HEX=r"[0-9a-f]{64}"
NATIVE_NAMES=["cell::version_content::tests::"+c for c in CASES]


def files(source=False):
    pack=(HERE/"evidence.zb64").read_bytes()
    need(sha(pack)==PACK,"outer pack")
    body=unpack(pack)
    need(sha(body)==BODY,"packet body")
    if source:
        need(project()==body,"parent reprojection")
    result=json.loads(body)
    return result,json.loads(result["jobs.json"])


def anchors(d):
    proof=json.loads(d["anchors.json"])
    need(root(proof)==TREE,"repository base")
    pub=json.loads(d["late184-published.json"])
    need(pub["after"]==pub["dest"]==COMMIT and pub["tree"]==TREE,"base publication")
    identities={}
    for key,path in PATHS.items():
        home,_,name=path.rpartition("/")
        h=blob(d[key])
        need(proof[home][name]==["100644",h],"Git object "+path)
        identities[path]=h
    erasure=d["rs187/erasure.rs"]
    need(all(t in erasure for t in ["const SHARD_HEADER_BYTES: usize = 81;",
        "CELL_RS46_DATA_SHARDS_V1: usize = 4;", "CELL_RS46_TOTAL_SHARDS_V1: usize = 6;",
        "shards.windows(2).all(|pair| pair[0].index < pair[1].index)",
        "RS46 shard order/duplicates", "pub fn index(&self) -> u8"]),"CRS1 code anchors")
    need("pub fn open_read_only(" in d["rs187/store.rs"] and
         "pub fn verify_cached" in d["rs187/version.rs"],"readback API")
    need("vector[\"wire_hex\"]"in d["rs187/tests.rs"] and
         "(0..32769)"in d["rs187/vtests.rs"] and ".chunks(16384)"in d["rs187/vtests.rs"],"fixture")
    accounting=d["rs187/accounting.py"]
    need(all(s in accounting for s in ("V2_DURATION_MS = 72 * 3600 * 1000",
          'v2_integer(criteria[name], name, 3)','"complete_replica_operators"',
          '"minimum_complete_replicas", "minimum_administrators", "minimum_failure_domains"',
          'result["effect_sha256"] == expected["effect_sha256"]',
          'joint_control_failure_domain_count', 'public_network_ready=False, production_activation=False')),
          "WAN arithmetic")
    need("at least three independent administrators and failure" in d["disc137/"+DOC]
         and "at least 72 hours" in d["disc137/"+DOC],"PN5 text")
    lock=proof["trillionnium"]["Cargo.lock"]
    need(lock==["100644","19530b3bce6b679ae87cb5b92b0578faf781c0b3"],"lock leaf")
    return dict(base_commit=COMMIT,base_tree=TREE,leaves=identities,
                lock_object=lock[1],launcher_lock_sha256=LOCK,tree_nodes=len(proof))


class Header:
    def __init__(self,b,magic):
        need(b.startswith(magic),"frame header")
        self.rest=b[len(magic):]

    def take(self,n):
        need(0<=n<=len(self.rest),"frame width")
        chunk,self.rest=self.rest[:n],self.rest[n:]
        return chunk

    def num(self,n):
        return int.from_bytes(self.take(n),"big")

    def frame(self):
        return self.take(self.num(4))

    def end(self):
        need(not self.rest,"frame end")


def metadata(d):
    """Read existing roster and chunk lengths only. No shard construction."""
    vec=json.loads(d["rs187/vector.json"])
    wire=bytes.fromhex(vec["wire_hex"])
    need(vec["schema"]=="trnm-cell-version-content-vector-v2" and
         vec["wire_bytes"]==len(wire)==3591,"TCV2 extent")
    pin=hashlib.sha512(b"TRNM/Cell/CompleteVersionContent/v2\0"+wire).hexdigest()
    need(pin==vec["commitment_sha512"],"content commitment")
    cloud=d["cloud/repair187.py"]
    need(re.findall(r"^wire=bytes.fromhex\('([0-9a-f]+)'\)$",cloud,re.M)==[wire.hex()] and
         re.findall(r"^pin=bytes.fromhex\('([0-9a-f]+)'\)$",cloud,re.M)==[pin],"cloud pinned bytes")
    two=Header(wire,b"TCV2")
    one=Header(two.frame(),b"TCV1")
    need(one.frame().startswith(b"TMR1") and one.frame().startswith(b"TCD1"),"framing")
    need(two.num(2)==one.num(2)==len(vec["files"])==4,"roster")
    chunks=[]
    links=[]
    for row in vec["files"]:
        raw=one.frame()
        locator=sha(b"trnm.cell-manifest.v1\0"+raw)
        need(row["locator"]==locator==two.take(32).hex(),"member pin")
        links.append(locator)
        need(row["payload_sha512"]==two.take(64).hex(),"existing payload metadata")
        cell=Header(raw,b"TCM1")
        cell.take(cell.num(1)+5*32)
        size=cell.num(8)
        cell.take(32)
        step=cell.num(4)
        count=cell.num(4)
        need(size==32769 and step==16384 and (size+step-1)//step==count==two.num(4)==3,
             "extent geometry")
        need(len(row["chunks_sha512"])==count,"content digest count")
        for i,h in enumerate(row["chunks_sha512"]):
            n=cell.num(4)
            need(n==min(step,size-i*step) and h==two.take(64).hex(),"chunk metadata")
            chunks.append(n)
            cell.take(32)
        cell.end()
    one.end()
    two.end()
    need(sorted(set(links))==links,"ordered and distinct TCM1")
    data=sum((s+3)//4 for s in chunks)
    headers=81*len(chunks)
    lane=data+headers
    need((data,headers,lane)==(32772,972,33744),"bytes per index")
    return dict(version=pin,wire_bytes=len(wire),members=len(links),chunks=len(chunks),
                chunk_lengths=chunks,payload=sum(chunks),padded_payload=4*data,
                zero_padding=4*data-sum(chunks),data_per_index=data,header_per_index=headers,
                bytes_per_index=lane,frames_per_target=4*len(chunks),
                read_per_target=4*lane,complete_payload_three=3*sum(chunks))


def cloud_receipt(d,j):
    need(set(j)==set(JOBS) and all(r["exit"]==0 and r["state"]=="succeeded"for r in j.values()),
         "outer wrappers")
    plan=j["s187repair"]
    src=sha(d["cloud/repair187.py"].encode())
    need(src==plan["embedded_source"]==SOURCE and
         (plan["accelerator"],plan["timeout_s"])==("cpu",360),"requested CPU source")
    dispatch=plan["output"].strip().splitlines()
    need(len(dispatch)==4 and dispatch[-1]=="dispatch [True, False]","dispatch accounting")
    ops={re.sub(r" [a-f0-9]{64} [0-9:T-]+Z$","",s)for s in dispatch[:-1]}
    need(ops=={"colab plan True None PLANNED","colab execute True None REMOTE_TERMINAL",
               "kaggle plan False NO_READY_ACCOUNT None"},"provider account states")
    raw=d["rs187/colab.json"].encode()
    need(sha(raw)==CLOUD and len(raw)==9358,"Colab result identity")
    line=f"source {src} manifest "+str(dict(sha256=CLOUD,size=len(raw)))
    need(j["s187receipt"]["output"].strip().splitlines()==[
         "state inspect 0 True None REMOTE_TERMINAL succeeded",line,
         "state collect 0 True None COLLECTED succeeded",line,
         f"frozen collected187.json {len(raw)} {CLOUD}"],"cloud download receipt")
    return dict(provider="Colab",state="COLLECTED",result_sha256=CLOUD,result_bytes=len(raw),
                script_sha256=src,kaggle="NO_READY_ACCOUNT",requested_accelerator="cpu")


def ledger(d,meta):
    """Integer accounting on existing reports. k is initial copies per holder."""
    doc=json.loads(d["rs187/colab.json"])
    need(doc.keys()=={"version","local_only","entries","network_operations","production"} and
         doc["version"]==meta["version"] and doc["local_only"]is True and
         doc["production"]is False and doc["network_operations"]==0,"no remote peers")
    lane=meta["bytes_per_index"]
    payloads=set()
    wire_ids={}
    rows=[]
    short=[]
    by_case=[]
    complete=0
    lines=iter(doc["entries"])
    alignment=[]
    for k,layout in SHAPES.items():
        for mask in range(8):
            held=[[] if mask&(1<<i) else ss for i,ss in enumerate(layout)]
            available=set(itertools.chain.from_iterable(held))
            base=dict(k=k,empty_mask=mask,distinct=len(available),reachable=len(available)>=4)
            case=dict(**base,initial_frames=3*k*meta["chunks"],initial_bytes=3*k*lane,
                      copies_remaining=(3-mask.bit_count())*k)
            by_case.append(case)
            if not base["reachable"]:
                need(dump(next(lines,None))==dump(base),"insufficient roster report")
                why=f"k={k} mask={mask} distinct={len(available)}"
                short.append(why)
                alignment.append(("SHORT",why))
                case.update(target_incoming=None,total_incoming=None)
                continue
            complete+=1
            incoming=[]
            for i,local in enumerate(held):
                r=next(lines,None)
                need(r and r.keys()==(base.keys()|{"indices","wire","target","read","remote_bytes","payload"}),
                     "complete receipt schema")
                order=list(dict.fromkeys(local+held[(i+1)%3]+held[(i+2)%3]))[:4]
                need(order==r["indices"] and len(set(order))==4 and set(order)<=available,"transfer order")
                need(re.fullmatch(HEX,r["wire"]) and re.fullmatch(HEX,r["payload"]),"digest shape")
                need(wire_ids.setdefault(tuple(order),r["wire"])==r["wire"],"same ordered wire")
                payloads.add(r["payload"])
                entered=lane*(4-len(local))
                incoming.append(entered)
                expected=dict(**base,target=i,indices=order,read=4*lane,remote_bytes=entered,
                              wire=r["wire"],payload=r["payload"])
                need(dump(expected)==dump(r),"accounting per target")
                rows.append(r)
                alignment.append(("REPLICA",r))
            need(sum(incoming)==(12-case["copies_remaining"])*lane,"three-target sum")
            case.update(target_incoming=incoming,total_incoming=sum(incoming))
    need(next(lines,"END")=="END" and len(alignment)==len(doc["entries"])==38,"receipt count")
    need(len(payloads)==1 and len(wire_ids)==len(set(wire_ids.values())),"shared payload identities")
    need((complete,len(short),len(rows))==(11,5,33),"scenario denominators")
    return dict(layouts=SHAPES,groups=16,groups_with_three_results=complete,
        insufficient_groups=len(short),insufficient=short,targets=len(rows),
        reads_total=sum(r["read"]for r in rows),conditional_incoming_total=sum(r["remote_bytes"]for r in rows),
        cells_checked=len(rows)*meta["members"],chunks_checked=len(rows)*meta["chunks"],
        payload_sha256=next(iter(payloads)),distinct_transfer_orders=len(wire_ids),
        orders_needing_sort=sum(x["indices"]!=sorted(x["indices"])for x in rows),
        cases=by_case),alignment


def candidate(d,stage):
    key=f"rs{stage}/formatted.rs"
    new=d[key]
    base=d["rs187/tests.rs"]
    need(new.startswith(base) and new[len(base):].count("#[test]")==1,"one additive test")
    proof=json.loads(d["anchors.json"])
    tree=root(proof,blob(new))
    if stage==187:
        need(ORDER not in new and tree=="b52f6514229fd0431458bff55e7b4843971ae93b",
             "original candidate")
    else:
        for item in ("formatted.rs","append.rs"):
            revised=d["rs188/"+item]
            need(revised.count(ORDER)==1 and revised.replace(ORDER,"")==d["rs187/"+item],
                 "unchanged source except sorted decoder input")
    tokens=["#[ignore =","fn "+CASES[0]+"()",".pin_for_owner(",".encode_chunk(",
            "drop(source);","for missing in 0u8..8","if union.len() < 4",
            "for (target, own)","tempfile::tempdir()","CellStoreV1::open(",
            "sent.update(wire);","parts.push(CellRs46ShardV1::decode("]
    if stage==188:
        tokens.append(ORDER)
    tokens+=["pin.recover_chunk(","pinned.verify_chunk(","dst.put_chunk(","drop(dst);",
             "CellStoreV1::open_read_only(&path)",".verify_cached(","assert_eq!(checked.content(), &content);",
             "attempted_scans: 1","reserved_payload_bytes: 131076","reserved_chunks: 12",
             "LOCAL_CRS1_REPLICA","assert_eq!((count, insufficient), (33, 5));"]
    pos=len(base)
    for term in tokens:
        pos=new.find(term,pos)
        need(pos>=0,"test source stage "+term)
        pos+=len(term)
    return dict(tree=tree,leaf=blob(new),file_sha256=sha(new.encode()))


def terminal(d,j,stage):
    folder=f"rs{stage}/"
    sources=candidate(d,stage)
    job=j[NATIVE[stage]]
    need(job["state"]=="succeeded" and job["exit"]==0,"outer exit")
    need(job["lock"]==LOCK and job["append_sha256"]==sha(d[folder+"append.rs"].encode()),"script pins")
    out=job["output"]
    tree=sources["tree"]
    need(re.findall(r"^tree ([a-f0-9]{40}) 5694 36222$",out,re.M)==[TREE]+[tree]*4,
         "tree continuity")
    need(f"tree-candidate {tree} {sources['leaf']} {sources['file_sha256']}" in out.splitlines(),
         "staged candidate identity")
    steps=[json.loads(s)for s in d[folder+"calls.jsonl"].splitlines()]
    manifest=["--manifest-path","trillionnium/Cargo.toml","-p","trnm-data-availability"]
    args=["--locked","--offline",*manifest,"--lib"]
    expect=[["bash","scripts/project-preflight.sh","--dev"],
            ["rustfmt","--edition","2021","--config","skip_children=true",TEST],
            ["cargo","fmt",*manifest,"--","--check"],
            ["bash","scripts/project-preflight.sh","--staged"],
            ["cargo","test",*args,"--no-run"],
            ["cargo","clippy",*args,"--tests","--","-D","warnings"]]
    need([s["cmd"] for s in steps]==expect,"command list")
    for c,n in zip(steps,("first-dev","first-rustfmt","first-format","staged-first","build-first","first-lint")):
        need(c["log"]==n+".log" and c["rc"]==0 and
             f"\n{n} 0 {c['size']} {c['sha256']} "in out, "inner exit and output "+n)
        if n in ("first-dev","staged-first"):
            line,=[s for s in out.splitlines() if s.startswith(n+" ")]
            receipt=line.split(" ",4)[4]
            need(len(receipt)+1==c["size"] and sha((receipt+"\n").encode())==c["sha256"]
                 and json.loads(receipt)["result"]=="PASS" and json.loads(receipt)["packages"]==26,
                 "preflight "+n)
    (name,binary,roster),=re.findall(r"^ready first (\S+) ("+HEX+r") ("+HEX+r") 1003$",out,re.M)
    attempts=[json.loads(s)for s in d[folder+"attempts.jsonl"].splitlines()]
    expected=[101,0,0]if stage==187 else [0,0,0]
    need([a["rc"]for a in attempts]==expected and
         re.findall(r"^codes (.*)$",out,re.M)==[str(expected)] and
         out.strip().endswith(f"terminal {max(expected)} {tree}"),"observed native terminal")
    result=[]
    for i,(a,case,rc) in enumerate(zip(attempts,NATIVE_NAMES,expected)):
        label=f"first-test-{i}"
        path=label+".log"
        data=d[folder+path]
        raw=data.encode()
        cmd=[case,"--exact","--nocapture","--test-threads=1"]+(["--ignored"] if i==0 else [])
        need(a==dict(label=label,binary=name,sha256=binary,argv=cmd,file=path,rc=rc,
                output_sha256=sha(raw),bytes=len(raw),elapsed_ns=a["elapsed_ns"]) and
             a["elapsed_ns"]>0 and f"run {label} {rc} {sha(raw)} " in out, "raw closure "+label)
        summary="ok. 1 passed; 0 failed" if rc==0 else "FAILED. 0 passed; 1 failed"
        need(data.count("running 1 test")==data.count("test result:")==1 and
             f"test {case} ... "in data and
             "test result: "+summary+"; 0 ignored; 0 measured; 1002 filtered out;"in data,
             "single exact summary")
        result.append(dict(case=case,rc=rc,sha256=sha(raw),bytes=len(raw)))
    return dict(**sources,outer_exit=job["exit"],terminal=max(expected),passed=expected.count(0),
        selected=len(attempts),binary_sha256=binary,roster_sha256=roster,tests=result,
        preflight_fmt_compile_clippy_exits=[c["rc"]for c in steps],features="default")


def extract(log):
    entries=[]
    for kind,content in re.findall(r"LOCAL_CRS1_(REPLICA|SHORT) ([^\n]+)",log):
        entries.append((kind,json.loads(content)if kind=="REPLICA"else content))
    return entries


def correspondence(d,j,alignment):
    early=terminal(d,j,187)
    log=d["rs187/first-test-0.log"]
    need(dump(extract(log))==dump(alignment[:2])and
         'Invalid("RS46 shard order/duplicates")'in log and
         "tests.rs:522:59:"in log and
         "pin.recover_chunk(&parts)" in d["rs187/formatted.rs"].splitlines()[521],
         "first terminal failure")
    idx=alignment[2][1]["indices"]
    need(idx==[4,5,0,1] and len(set(idx))==4 and idx!=sorted(idx),"next request order")
    early.update(whole_target_test_passed=False,prior_target_outputs=2,
                 next_selection_from_cloud_and_source=idx,observed_error="RS46 shard order/duplicates")
    late=terminal(d,j,188)
    need(early["binary_sha256"]!=late["binary_sha256"] and early["roster_sha256"]==late["roster_sha256"],
         "changed binary, unchanged tests")
    need(dump(extract(d["rs188/first-test-0.log"]))==dump(alignment),"all receipts in recorded order")
    raw=d["rs188/records.json"].encode()
    expected=dict(rows=[x for k,x in alignment if k=="REPLICA"],short=[x for k,x in alignment if k=="SHORT"])
    need(raw==json.dumps(expected,sort_keys=True).encode() and
         f"evidence {len(raw)} {sha(raw)}" in j[NATIVE[188]]["output"].strip().splitlines(),"cross-source output")
    late.update(whole_target_test_passed=True,replicas=len(expected["rows"]),
                insufficient=len(expected["short"]),records_sha256=sha(raw))
    return dict(initial=early,sorted=late)


def verify(source=False):
    d,j=files(source)
    basis=anchors(d)
    meta=metadata(d)
    cloud=cloud_receipt(d,j)
    account,rows=ledger(d,meta)
    native=correspondence(d,j,rows)
    sorted_tree=native["sorted"]["tree"]
    sorted_leaf=native["sorted"]["leaf"]
    identity=json.loads(d["replica188.json"])
    config=json.loads(d["replica188-config.json"])
    policy=json.loads(d["late184-published.json"])
    need(sorted_tree=="8115338ac6964e52f3717fe210632c8bfa2522e1" and
         (config["parent"],config["ancestor"],config["root"],config["files"])==
         (COMMIT,TREE,sorted_tree,[[TEST,"stage96/rs188/formatted.rs"]]),"source plan")
    need(identity==dict(parent=COMMIT,ancestor=TREE,tree=sorted_tree,idx=0,
                        branch=policy["branch"],dest="b8268b81d86139bd6705a12b55c90f46d3f359a9",
                        files=[[TEST,sorted_leaf]]),"sorted source record")
    need(json.loads(d["replica188-published.json"])==dict(identity,after=identity["dest"]),"published revision")
    review=json.loads(d["review.json"])
    dev,path,push,last=[line.strip() for line in review["output"].splitlines()if line.strip()]
    common=dict(result="PASS",project="trillionnium-chain",packages=26,branch=identity["branch"],
                remote_policy_mutated=False)
    need((review["exit"],review["state"])==(0,"succeeded") and
         json.loads(dev)==dict(common,mode="--dev")and json.loads(push)==dict(common,mode="--push")and
         path==TEST+" "+sorted_leaf and last=="verified "+identity["dest"]+" "+sorted_tree,
         "publication readback")
    basis.update(published_commit=identity["dest"],published_tree=sorted_tree,
                 branch=identity["branch"],remote_ci_status=None)
    confirmed=[dict(k=c["k"],mask=c["empty_mask"],incoming=c["total_incoming"])
               for c in account["cases"]if c["reachable"]]
    ref=dict(targets=account["targets"],short=account["insufficient"],
             ok_scenarios=confirmed,checked_chunks=account["chunks_checked"],full_payload=meta["payload"],
             production=False,operators_verified=0,network_calls=0,
             source=native["sorted"]["file_sha256"],output=native["sorted"]["records_sha256"])
    need(dump(ref)==dump(json.loads(d["rs188/result.json"])),"independent prior comparison")
    return dict(provenance=basis,cloud=cloud,native=native,geometry=meta,accounting=account,
                scope=dict(independent_operators_verified=0,remote_shard_operations=0,
                    wan_campaign=False,physical_network_bytes_measured=False,
                    simultaneous_physical_replicas_verified=False,production=False,
                    original_source_pin_validated=True,recomputed_shard_codewords=False))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--source",action="store_true")
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    reply=dump(verify(args.source))
    if args.check:
        need((HERE/"verified.json").read_bytes()==reply,"frozen reply")
        print("OK",sha(reply))
    else:
        sys.stdout.buffer.write(reply)
