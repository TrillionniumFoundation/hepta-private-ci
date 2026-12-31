"""Aggregate checks on Git objects only. Never unpack into files or import historical code."""
import argparse,base64,csv,hashlib,io,json,lzma,math,re,struct,tarfile,zipfile,zlib
from pathlib import Path,PurePosixPath
from collections import Counter
def check(ok,message="verification"):
    if not ok:raise ValueError(message)
def sha(b):return hashlib.sha256(b).hexdigest()
CAP=96<<20
def decode(x):
    if x.startswith(b"\x1f\x8b"):
        d=zlib.decompressobj(31)
        out=d.decompress(x,CAP)
        check(d.eof and not d.unused_data and not d.unconsumed_tail)
        return out
    if x.startswith(b"\xfd7zXZ\0"):
        d=lzma.LZMADecompressor(memlimit=CAP)
        out=d.decompress(x,max_length=CAP)
        check(d.eof and not d.unused_data)
        return out
    raise ValueError("unknown frame")
def members(x):
    consumed=n=0
    seen=set()
    def take(name,size):
        nonlocal consumed,n
        n+=1
        consumed+=size
        check(0<=size<=CAP and consumed<=CAP and n<=12000)
        p=PurePosixPath(name)
        check(not p.is_absolute() and ".."not in p.parts and "\\" not in name and len(name)<4096 and name not in seen)
        seen.add(name)
    if x.startswith(b"PK"):
        with zipfile.ZipFile(io.BytesIO(x))as z:
            for row in z.infolist():
                if row.is_dir():continue
                take(row.filename,row.file_size)
                check(row.compress_type in (0,8) and not row.flag_bits & 1)
                with z.open(row) as f:y=f.read(row.file_size+1)
                check(len(y)==row.file_size and row.CRC==zlib.crc32(y))
                yield row.filename,y
    else:
        with tarfile.open(fileobj=io.BytesIO(x),mode="r:")as t:
            for row in t:
                if row.isdir():continue
                check(row.isfile()and not row.sparse)
                take(row.name,row.size)
                y=t.extractfile(row).read(row.size+1)
                check(len(y)==row.size)
                yield row.name,y
def canonical(x):
    return json.dumps(x,separators=(",",":"),sort_keys=True,allow_nan=False).encode()
def unique(pairs):
    out={}
    for k,v in pairs:
        check(k not in out,"duplicate")
        out[k]=v
    return out
def parse(s):
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:check(False,"nonfinite"))

# No raw payload, source path, credential, device name or individual line in reports.
ORIGIN=42322
ROW=struct.Struct(">HI32s")
PRIMARY="eb77f482b5d34b1e5ce12ff938ff3cb3a2bd7fc0cba08da19bf4b565d0867daf"
FULL="5d77d682d6f3f943902dc7bdf238676529a9123cb704837dc59e41d031c8cae4"
LEDGER="c90044b7c51fed47dbf7dffe66aa9287e669e73ce5aa0d2376f94ce10656aa7a"
OPAQUE=re.compile(r"(?i)(?:^|[/_.-])(?:log|logs|stdout|stderr|txt|host|device|devices|private|credential|secret|token|capture|account|user|personal|authorization|auth|network|trace|session|blind|target|labels|screen|machine|profile|environment|manifest|receipt|personal|phone|actors?|request|jobs|hardware|runner)(?:[/_.-]|$)")
def orders(args):
    if args.aliases:
        z=parse(args.aliases.read_bytes())
        check(sha(canonical(z))==FULL,"alias map")
        r=[[k,min(p),p[min(p)][0]]for k,p in sorted(z.items())]
    else:
        b=args.ledger.read_bytes()
        check(sha(b)==LEDGER)
        r=[[k,p,t]for k,_,_,_,_,p,t in map(parse,b.splitlines())]
    check(sha(canonical(r))==PRIMARY and len(r)==44762)
    return r

def pair(order,mask):
    old=[k for i,(k,p,t)in enumerate(order)if not mask>>i&1]
    rem=[k for i,(k,p,t)in enumerate(order)if mask>>i&1]
    return dict(covered=len(old),remaining=len(rem),covered_ids_sha256=sha(canonical(old)),
                remaining_ids_sha256=sha(canonical(rem)),remaining_zero_based_ledger_hex=format(mask,"x"))
def initial():
    return dict(mixed_through_phase31=ORIGIN,identity_only=0,structural=0,numerical=0)
def read(root,oid):
    x=(root/oid).read_bytes()
    check(hashlib.sha1(("blob %d\0"%len(x)).encode()+x).hexdigest()==oid,"Git object identity")
    return x

def category(p,x):
    # Never parse log text. Protect personal data even if a filename is misleading.
    if OPAQUE.search(p):return "identity"
    try:
        if p.endswith((".json",".jsonl")) and len(x)<=12<<20:
            if p.endswith(".json"):
                y=parse(x)
                if isinstance(y,(dict,list)):return "json_structure"
            else:
                n=0
                for row in io.BytesIO(x):
                    check(isinstance(parse(row),(dict,list)))
                    n+=1
                if n:return "json_lines"
        if x.startswith((b"\x1f\x8b",b"\xfd7zXZ")):
            decode(x)
            return "compression_stream"
        if x.startswith(b"PK\x03\x04") or x[257:262]==b"ustar":
            n=sum(1 for name,data in members(x))
            if n:return "member_boundaries"
    except (ValueError,TypeError,EOFError,OverflowError,OSError,RuntimeError,RecursionError,tarfile.TarError,zipfile.BadZipFile,zlib.error,lzma.LZMAError):
        return "identity"
    return "identity"

def hierarchy(p):
    root=p.partition("/")[0]
    if root not in {"qualification","tools","experiments","research","docs","codex-rs","qa"}:root="other"
    suffix=Path(p).suffix.lower()
    if suffix not in {".json",".jsonl",".txt",".gz",".log",".stdout",".stderr",".bin",".xz",".tar",".zip",".npz",".tgz",".png"}:suffix="other"
    return root,suffix,p.count("/")+1

def main():
    a=argparse.ArgumentParser()
    a.add_argument("cache",type=Path)
    a.add_argument("previous",type=Path)
    o=a.add_mutually_exclusive_group(required=True)
    for k in ("ledger","aliases"):o.add_argument("--"+k,type=Path)
    how=a.add_mutually_exclusive_group(required=True)
    for k in ("proof","ranks"):how.add_argument("--"+k,type=Path)
    u=a.parse_args()
    order=orders(u)
    previous=parse(u.previous.read_bytes())
    bits=int(previous["remaining_zero_based_ledger_hex"],16)
    check(bits.bit_length()<=44762)
    check(all(previous[k]==t for k,t in pair(order,bits).items()),"previous mask")
    by_level=previous.get("levels_since_phase31",initial()).copy()
    check(sum(by_level.values())==previous["covered"] and by_level["mixed_through_phase31"]==ORIGIN)
    cert=None
    if u.ranks:
        ranks=parse(u.ranks.read_bytes())
    else:
        report=parse(u.proof.read_bytes())
        blob=base64.b64decode(report["witness_zlib_base64"],validate=True)
        z=zlib.decompressobj()
        b=z.decompress(blob,ROW.size*44762+1)
        check(z.eof and not(z.unused_data or z.unconsumed_tail))
        cert=list(ROW.iter_unpack(b))
        ranks=[r[0]for r in cert]
    check(ranks==sorted(set(ranks))and len(ranks)>0 and all(type(i)is int and 0<=i<44762 for i in ranks))
    by_type=Counter();by_origin=Counter();by_depth=Counter();by_suffix=Counter()
    manifest=[];ids=[];identity=[];structural=[];total=0
    for j,i in enumerate(ranks):
        check(bits>>i&1,"counted twice")
        key,p,t=order[i]
        x=read(u.cache,key)
        item=(i,len(x),hashlib.sha256(x).digest())
        if cert is not None:check(item==cert[j],"receipt mismatch")
        manifest.append(ROW.pack(*item));ids.append(key);bits^=1<<i
        total+=len(x)
        family=category(p,x)
        by_type[family]+=1
        root,suffix,depth=hierarchy(p)
        by_origin[root]+=1;by_depth[str(depth)]+=1;by_suffix[suffix]+=1
        if family=="identity":identity.append(key)
        else:structural.append(key)
    by_level["identity_only"]+=len(identity)
    by_level["structural"]+=len(structural)
    payload=b"".join(manifest)
    receipt=(base64.b64encode(zlib.compress(payload,9)).decode("ascii")
             if cert is None else report["witness_zlib_base64"])
    state=pair(order,bits)
    check(state["covered"]==sum(by_level.values())==previous["covered"]+len(ranks))
    state.update(prior=previous["covered"],prior_sha256=sha(u.previous.read_bytes()),added=len(ranks),
        bytes_new=total,origin=dict(by_origin),depth=dict(by_depth),suffix=dict(by_suffix),
        evidence=dict(by_type),levels_since_phase31=by_level,
        object_only_ids_sha256=sha(canonical(identity)),structural_ids_sha256=sha(canonical(structural)),
        ledger_sha256=LEDGER,primary_oid_path_tip_sha256=PRIMARY,added_ids_sha256=sha(canonical(ids)),
        record_content_sha256=sha(payload),witness_zlib_base64=receipt)
    if cert is not None:check(state==report,"full receipt")
    print(canonical(state).decode())
if __name__=="__main__":main()
