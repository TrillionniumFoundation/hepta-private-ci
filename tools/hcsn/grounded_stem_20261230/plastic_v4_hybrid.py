"""Appendable per-frame choice between the bounded schema and a smaller zlib representation."""
import argparse
from pathlib import Path
from struct import pack,unpack_from
import json
import zlib
if __package__:
    from . import plastic_v4_eval as e
else:
    import plastic_v4_eval as e
c,v,need = e.c,e.v,e.need
MAGIC=b"HCSNV402"
HERE=Path(__file__).resolve().parent


def encode(frame):
    bounded=c.encode_frame(frame)
    compressed=zlib.compress(frame,9)
    extra=b"\2"+pack(">I",len(compressed))+compressed
    return extra if len(extra)<len(bounded) else bounded


def restore(blob,witness,count):
    need(0<=count<=96 and len(blob)>=48 and blob[:8]==MAGIC,"hybrid header")
    raw=bytearray(c.MAGIC+blob[8:48])
    cursor=48
    for i in range(count):
        need(cursor+5<=len(blob) and blob[cursor]<=2,"missing tag or length")
        tag=blob[cursor]
        n=unpack_from(">I",blob,cursor+1)[0]
        if tag==2:
            end=cursor+5+n
            need(0<n<=131108 and end<=len(blob),"stream length")
            decoder=zlib.decompressobj()
            frame=decoder.decompress(blob[cursor+5:end],131109)
            need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
                 and 37<=len(frame)<=131108,"stream")
            need(len(c.encode_frame(frame))>n+5,"unprofitable stream")
            raw+=b"\0"+frame
        else:
            end=cursor+37+n-tag*c.SAVING
            need(end<=len(blob) and end>cursor+37,"verbatim length")
            original=blob[cursor:end]
            c.decode_frame(original)
            raw+=original
        cursor=end
    need(cursor==len(blob),"extra frame")
    return c.recover(bytes(raw),witness,count)


def run(report,session,binary,folder):
    j,w=[(session/k).read_bytes() for k in e.local.NAMES]
    e.local.inspect(report,j,w)
    frames=list(c.chunks(j))
    prefix=MAGIC+j[:40]
    need(restore(prefix,w[:112],0)==j[:40],"empty prefix")
    pieces=[]
    rejected=0
    cursor=40
    for i,frame in enumerate(frames,1):
        piece=encode(frame)
        need(len(piece)<=len(c.encode_frame(frame)),"length bound")
        pieces.append(piece)
        prefix+=piece
        cursor+=len(frame)
        witness=w[:112*(i+1)]
        need(restore(prefix,witness,i)==j[:cursor],"prefix")
        rejected+=e.reject(lambda:restore(prefix[:-1],witness,i),"truncation")
        rejected+=e.reject(lambda:restore(prefix,witness[:-1],i),"missing witness")
    rejected+=e.reject(lambda:restore(prefix+b"x",w,96),"suffix")
    counts=e.per_update(list(map(len,pieces)),160)
    need(sum(counts)==len(prefix)+len(w) and max(counts)<=2432,"hybrid budget")
    folder.mkdir(exist_ok=False)
    with (folder/"hybrid.dat").open("xb") as out:
        out.write(prefix)
    recovered=restore((folder/"hybrid.dat").read_bytes(),w,96)
    need(recovered==j,"journal identity")
    rust=e.cold(binary,folder/"restored",report,recovered,w)
    return dict(mode=report["mode"],report=v.digest(report),journals=report["journals"],
                summary=e.size_summary(counts),counts=counts,cold=rust,
                prefix_checks=97,rejections=rejected,decoded=v.checksum(folder/"restored"/e.local.NAMES[0]),
                modes=[sum(x[0]==i for x in pieces) for i in range(3)],
                encoded=v.checksum(folder/"hybrid.dat"))


def verify(d):
    need(d["code"]==v.checksum(Path(__file__)) and d["dependencies"]==e.pins()
         and v.ishash(d["binary"]) and not d["admission"] and not d["runtime_changed"],"scope")
    for row,mode in zip(d["rows"],e.local.MODES,strict=True):
        ref=e.local.load(mode)[0]
        need(row["mode"]==mode and row["report"]==v.digest(ref)
             and row["journals"]==ref["journals"] and row["decoded"]==ref["journals"][e.local.NAMES[0]]
             and v.ishash(row["encoded"]) and sum(row["modes"])==96,"files")
        need(row["summary"]==e.size_summary(row["counts"]) and all(
            0<x<=bound for x,bound in zip(row["counts"],[2227]+[2067]*9+[2070]*22,strict=True)),
            "size")
        need(row["cold"]==dict(cold_replayed=32,observations_rejected=32,matched_costs=160,
             matched_subjects=32,model_calls=0,authority="DENY_ALL")
             and row["prefix_checks"]==97 and row["rejections"]==193,"readback")
        print(mode,row["summary"],row["modes"])


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",nargs=6,metavar=("BINARY","REPORT_A","SESSION_A",
                                             "REPORT_B","SESSION_B","NEW_WORK"))
    args=parser.parse_args()
    if args.run:
        binary,a,sa,b,sb,work=map(Path,args.run)
        work.mkdir(exist_ok=False)
        result=dict(code=v.checksum(Path(__file__)),dependencies=e.pins(),binary=v.checksum(binary),
                    zlib=zlib.ZLIB_RUNTIME_VERSION,runtime_changed=False,admission=False,rows=[])
        for mode,path,src in zip(e.local.MODES,(sa,sb),(a,b),strict=True):
            rep=json.loads(src.read_bytes())
            need(rep["mode"]==mode,"input order")
            result["rows"].append(run(rep,path,binary,work/mode))
        print(json.dumps(result,indent=2,sort_keys=True))
    else:
        verify(json.loads((HERE/"plastic_v4_hybrid_results.json").read_bytes()))
