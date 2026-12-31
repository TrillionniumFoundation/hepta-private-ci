"""Replay the post-36 identity ledger. Optional raw-object rechecks never parse logs."""
import argparse,base64,hashlib,json,pathlib,re,struct,zlib
ROW=struct.Struct(">HI32s")
PRIMARY="eb77f482b5d34b1e5ce12ff938ff3cb3a2bd7fc0cba08da19bf4b565d0867daf"
ALIAS="5d77d682d6f3f943902dc7bdf238676529a9123cb704837dc59e41d031c8cae4"
LEDGER="c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a"
ORIGINAL="5eaeb7f6b4dfd8c3f8efd1772580fe794803aeee"
ID_SHA="64e079da337797749bebae7d3b07489f200f3aeb0819cf8333217cb7910c4259"
def check(ok,msg="verification"):
    if not ok:raise ValueError(msg)
def git(x):return hashlib.sha1(("blob %d\0"%len(x)).encode()+x).hexdigest()
def sha(x):return hashlib.sha256(x).hexdigest()
def stable(x):return sha(json.dumps(x,ensure_ascii=True,separators=(",",":"),sort_keys=True).encode())
def validate_order(a):
    check(len(a)==44762 and a==sorted(set(a)) and all(re.fullmatch("[0-9a-f]{40}",s)for s in a))
    check(sha(bytes.fromhex("".join(a)))==ID_SHA)
    return a
def order(args):
    if args.ordered_ids:
        b=args.ordered_ids.read_bytes()
        check(len(b)==44762*20)
        return validate_order([b[i:i+20].hex()for i in range(0,len(b),20)])
    if args.aliases:
        z=json.loads(args.aliases.read_bytes())
        check(stable(z)==ALIAS)
        r=[[k,min(p),p[min(p)][0]]for k,p in sorted(z.items())]
    else:
        raw=args.ledger.read_bytes()
        check(sha(raw)==LEDGER)
        r=[[k,p,t]for k,_,_,_,_,p,t in map(json.loads,raw.splitlines())]
    check(stable(r)==PRIMARY)
    return validate_order([k for k,p,t in r])
def verify_set(a,r):
    mask=int(r["remaining_zero_based_ledger_hex"],16)
    check(mask.bit_length()<=len(a))
    for k,v in [("covered",0),("remaining",1)]:
        s=[b for i,b in enumerate(a)if mask>>i&1==v]
        check(len(s)==r[k]and stable(s)==r[k+"_ids_sha256"])
    levels=r["levels_since_phase31"]
    check(sum(levels.values())==r["covered"]and levels["mixed_through_phase31"]==42322)
    check(r["ledger_sha256"]==LEDGER and r["primary_oid_path_tip_sha256"]==PRIMARY)
    return mask
def witness(report):
    x=base64.b64decode(report["witness_zlib_base64"],validate=True)
    obj=zlib.decompressobj()
    payload=obj.decompress(x,44762*ROW.size+1)
    check(obj.eof and not obj.unused_data and not obj.unconsumed_tail and sha(payload)==report["record_content_sha256"])
    items=list(ROW.iter_unpack(payload))
    check(0<len(items)==report["added"] and sum(n for i,n,w in items)==report["bytes_new"])
    check([i for i,n,w in items]==sorted({i for i,n,w in items}))
    return items
def run(args):
    a=order(args)
    raw=args.previous.read_bytes()
    check(git(raw)==ORIGINAL)
    previous=json.loads(raw)
    mask=verify_set(a,previous)
    checked=0
    for doc in args.following:
        report=json.loads(doc.read_bytes())
        check(report["prior_sha256"]==sha(raw)and report["prior"]==previous["covered"])
        items=witness(report)
        ranked=[]
        for i,n,digest in items:
            check(i<len(a) and mask>>i&1)
            oid=a[i];ranked.append(oid);mask^=1<<i
            if args.cache:
                p=args.cache/oid
                check(p.is_file()and not p.is_symlink()and p.stat().st_size==n)
                b=p.read_bytes()
                check(git(b)==oid and hashlib.sha256(b).digest()==digest)
                checked+=1
        check(stable(ranked)==report["added_ids_sha256"])
        check(mask==verify_set(a,report))
        levels=report["levels_since_phase31"];old=previous["levels_since_phase31"]
        check(set(old)==set(levels)and all(levels[k]>=old[k]for k in old))
        check(sum(report["evidence"].values())==len(items))
        for k in ("origin","suffix","depth"):check(sum(report[k].values())==len(items))
        if report.get("numerical_ids_sha256"):
            study=json.loads(doc.with_name("history_rls_archives.json").read_bytes())
            check([(r["i"],r["n"],bytes.fromhex(r["sha"]))for r in study]==items)
            check(ranked==[r["oid"]for r in study] and stable(ranked)==report["numerical_ids_sha256"])
            check(levels["numerical"]==old["numerical"]+len(items))
        previous=report
        raw=doc.read_bytes()
    print(json.dumps({"covered":previous["covered"],"remaining":previous["remaining"],"bytes_rechecked_objects":checked,
        "levels_since_phase31":previous["levels_since_phase31"]},sort_keys=True))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("previous",type=pathlib.Path)
    p.add_argument("following",type=pathlib.Path,nargs="+")
    z=p.add_mutually_exclusive_group(required=True)
    for key in ("ordered_ids","aliases","ledger"):z.add_argument("--"+key,type=pathlib.Path)
    p.add_argument("--cache",type=pathlib.Path)
    run(p.parse_args())
