from pathlib import Path
import sys,json,hashlib,time
D=Path(__file__).resolve().parent
E=D.parent
W=E.parent/"work"
sys.path[:0]=[str(D),str(W/"np"),str(E/"joint_books"),str(E/"joint_story")]

import os,subprocess,resource
from books import np,sha,physical,heads,require,block,REF,IDS,predict,direct
from attention import read,qkv,counter
from bench import Engine,MODES,BYTES,FLAGS
ARMS=("sty2","qkv","shift","content_1_4","content_1_2")
METRICS=("accuracy","brier","nll")
def scores(keys,y,n,bank):
    return {seed:{k:predict(keys,y,n,m) for k,m in pair.items()} for seed,pair in bank.items()}

def means(rows):
    return {k:{m:float(np.mean([s[k][m] for s in rows.values()])) for m in METRICS}
            for k in ("kn4","kn8")}

def summary(rows):
    out={}
    for a in ARMS:
        stats=[r["means"][a] for r in rows.values()]
        out[a]=dict(metrics=means(dict(enumerate(stats))),
                    changed_by_width=np.sum([r["wrong"][a] for r in rows.values()],axis=0).tolist(),
                    affected_positions=sum(r["positions"][a] for r in rows.values()),
                    unequal_prediction_hashes=sum(r["distributions"][a] for r in rows.values()))
    return out

def report():
    require(all(os.environ.get(k)=="1" for k in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS")))
    c,info=physical()
    bank=heads(c)
    weights=read()
    sdk=Engine(c,weights)
    cfg=dict(matrix=info["matrix"],words=info["words"],qkv=sha((D/"QKV.f32.base64").read_bytes()),
             nonzero=[int(np.count_nonzero(p)) for p in weights],
             cols={s:{k:m.measure["bytes"] for k,m in pair.items()} for s,pair in bank.items()},
             coef=sdk.coef.tolist(),table_sha=sha(sdk.table.tobytes()),
             rows=512*len(IDS),T=64,valid_history_keys=512*len(IDS)*sum(range(57,65)),
             inputs=512*64*len(IDS),persistent_bytes=BYTES,
             packed8_table_bytes=89*4,factored8_table_bytes=(648+2048)*4)
    books={};runtime={};panels=[]
    synth=counter(weights)
    for name in IDS:
        x,y,n=block(name)
        panels.append(x)
        ref=REF["books"][name]
        st=time.perf_counter_ns()
        sty,state=c.decode(x)
        ct=time.perf_counter_ns()-st
        require(state==ref["window"]["bounded"])
        integer=direct(x)
        require(sha(sty.tobytes())==ref["window"]["histories"])
        require(np.array_equal(integer,sty))
        require(sdk.check(x,integer,state)==len(MODES))
        times={"sty2_np":ct}
        keys=dict(sty2=sty,shift=integer)
        dense={}
        for tag,amp,win in (("qkv",1/16,None),("window",1/16,8),
                            ("content_1_4",.25,None),("content_1_2",.5,None)):
            st=time.perf_counter_ns()
            k,dense[tag]=qkv(x,weights,content=amp,window=win)
            times[tag+"_np"]=time.perf_counter_ns()-st
            if tag in ("qkv","window"):
                require(np.array_equal(k,integer))
            if tag!="window":keys[tag]=k
        rows={};wrong={};diff={};positions={}
        for tag in ARMS:
            err=keys[tag]!=integer
            wrong[tag]=err.sum(axis=1).tolist()
            positions[tag]=int(np.count_nonzero(err.any(axis=0)))
            st=time.perf_counter_ns()
            rows[tag]=scores(keys[tag],y,n,bank)
            times["head_"+tag]=time.perf_counter_ns()-st
            diff[tag]=sum(p["distribution"]!=ref["rows"][s]["scores"][k]["distribution"]
                 for s,d in rows[tag].items() for k,p in d.items())
            if tag in ("sty2","qkv","shift"):
                for s,d in rows[tag].items():
                    for k,p in d.items():require(p==ref["rows"][s]["scores"][k],tag+" "+s+" "+k)
        logged={"same":rows["sty2"]}
        for tag in ARMS:
            if rows[tag]!=logged["same"]:logged[tag]=rows[tag]
        books[name]=dict(dense=dense,wrong=wrong,positions=positions,distributions=diff,
            rows=logged,means={a:means(rows[a]) for a in ARMS},
            timing_paths_checked=list(MODES),full_state_match=True)
        runtime[name]=times
        print(name,positions,diff,flush=True)
    joined=np.concatenate(panels,axis=0)
    result=dict(config=cfg,books=books,synthetic=synth,summary=summary(books))
    print("bench",flush=True)
    timer=dict(native_repetitions=sdk.timing(joined),whole_book_ns=runtime,
               compiler=subprocess.check_output(["cc","-dumpfullversion"]).decode().strip(),
               flags=FLAGS,numpy=np.__version__,python=sys.version.split()[0],
               process_maxrss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return result,timer

if __name__=="__main__":
    data,timer=report()
    dest=W/"joint_text_attention"
    if len(sys.argv)==2 and sys.argv[1]=="--write":
        dest=D
        require(not (D/"REVIEW.sha256").exists())
    else:require(len(sys.argv)==1)
    for name,obj in (("RESULTS.json",data),("TIMES.json",timer)):
        buf=(json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(",",":"))+"\n").encode()
        if dest==D:
            with (dest/name).open("xb") as f:f.write(buf)
        elif name=="RESULTS.json":
            require(buf==(D/name).read_bytes(),"numerical or source mismatch")
        print(name,len(buf),sha(buf))
    print(data["summary"])
