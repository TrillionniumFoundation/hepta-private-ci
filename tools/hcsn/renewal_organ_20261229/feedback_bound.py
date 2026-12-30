"""Causal-order replay on previously used public folds. No new corpus or label lookup in predict."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import argparse
import json
import sys
import numpy as np

D=Path(__file__).resolve().parent
if not (D/"feedback_cells.py").is_file():
    D=Path.cwd()
sys.path[:0]=[str(D),str(D.parents[2])]
import feedback_cells as f
from intent_patch import names as snips_names

# (maximum extra literals, may test absence). All arms retain the original support gate.
ARMS={"primary":(0,False),"present1":(1,False),"signed1":(1,True),
      "signed2":(2,True),"signed3":(3,True),"grow":(3,True),"grow_pre":(3,True)}
read=lambda p:json.loads(p.read_text())
digest=lambda v:f.sha256(bytes(v)).hexdigest()


def batches(args,width):
    """I/O boundary. HWU sources are grouped by class. Only texts and priors reach predict."""
    if width==7:
        for key,folder in (("known",args.test),("next",args.dev)):
            base=read(D/"results"/("intent_"+key+".json"))["candidate"]["labels"]
            def reveal(folder=folder,key=key):
                return [snips_names.index(s) for s in f.corpus(folder,key,1)]
            yield key,f.corpus(folder,key,0),base,reveal
        return
    import home_field
    names=home_field.build()[0]
    manifest=read(D/"home_folds.json")["folds"]
    receipts=read(D/"results/home_edit/result.json")["rows"]
    for k in range(2,11):
        files=manifest[str(k)]["files"]
        texts=[]; sizes=[]
        for name in names:
            file=name+".txt"
            b=(args.more/str(k)/file).read_bytes()
            f.check(f.sha1(b"blob %d\0"%len(b)+b).hexdigest()==files[file],"fold")
            lines=[s.strip() for s in b.decode("utf-8-sig").splitlines() if s.strip()]
            sizes.append(len(lines))
            texts.extend(lines)
        order=np.random.default_rng(290642+k).permutation(len(texts))
        receipt=D/"results/home_edit"/("sealed-%d.json"%k)
        f.check(f.sha(receipt)==receipts[k-2]["receipt"],"prior")
        def reveal(sizes=sizes,order=order):
            return np.repeat(np.arange(width),sizes)[order].tolist()
        yield str(k),[texts[i] for i in order],read(receipt)["arms"]["edited"],reveal


def predict(width,views,base,primary,split,engine=None):
    # Each rule has a parent cue, zero or more Boolean tests, and a class.
    out=[]; sources=[]; nominations=conflicts=0
    for cues,b in zip(views,base,strict=True):
        hits={a:primary[a][0] for a in cues if a in primary}
        labels=set(hits.values())
        for a in cues & split.keys():
            for tests,t in split[a]:
                if all((d in cues)==flag for d,flag in tests):
                    hits[a]=t
                    labels.add(t)
        dest=next(iter(labels)) if len(labels)==1 else -2 if labels else -1
        nominations+=dest>=0
        conflicts+=dest==-2
        sources.append(frozenset(hits) if dest>=0 and dest!=b else frozenset())
        out.append(f.hia_vote(engine,int(b),dest,width))
    log=dict(rows=len(base),nominations=nominations,conflicts=conflicts,
             changed=sum(x!=b for x,b in zip(out,base)),trace=digest(out))
    return out,sources,log


def solver(views,y,keys,post):
    """Exact maximum distinct-text support in the bounded signed-conjunction family."""
    @lru_cache(None)
    def search(i,ids,depth,signed):
        wrong=[j for j in ids if y[j]!=y[i]]
        if not wrong:
            return -len({keys[j] for j in ids}),0,()
        if not depth:
            return 0,0,()
        def diff(j):
            return views[i]^views[j] if signed else views[i]-views[j]
        # Every feasible refinement must exclude this counterexample by one of these tests.
        opts=min((diff(j) for j in wrong),key=len)
        best=(0,0,())
        for d in sorted(opts):
            positive=d in views[i]
            new_ids=(ids & post[d]) if positive else (ids - post[d])
            n,c,tail=search(i,new_ids,depth-1,signed)
            if n<0:
                best=min(best,(n,c+1,tuple(sorted(tail+((d,positive),)))))
        return best
    @lru_cache(None)
    def feasible(i,ids):
        # Unbounded number of signed predicates. Stop at the first pure, supported rule.
        good=frozenset(j for j in ids if y[j]==y[i])
        n=len({keys[j] for j in good})
        if n<f.DEFAULT:
            return 0,()
        if good==ids:
            return n,()
        witness=min(ids-good,key=lambda j:(len(views[i]^views[j]),tuple(sorted(views[i]^views[j]))))
        choices={}
        for d in sorted(views[i]^views[witness]):
            flag=d in views[i]
            rest=(ids & post[d]) if flag else (ids - post[d])
            choices.setdefault(rest,(d,flag))
        for rest,term in sorted(choices.items(),key=lambda u:(-len(u[0]&good),len(u[0]),u[1])):
            n,tail=feasible(i,rest)
            if n:
                return n,tuple(sorted((term,)+tail))
        return 0,()
    def best(i,roots,arm):
        depth,signed=ARMS[arm]
        if not depth or not roots:
            return 0,None
        n,_,a,tests=min((n,c,a,t) for a in roots for n,c,t in
                        (search(i,frozenset(post[a]),depth,signed),))
        if -n<f.DEFAULT and arm.startswith("grow"):
            for r in sorted(roots):
                size,terms=feasible(i,frozenset(post[r]))
                if size:
                    return size,(r,terms,y[i])
        return -n,(a,tests,y[i])
    return best


def collisions(groups,y):
    buckets=defaultdict(Counter)
    for key,t in zip(groups,y,strict=True):
        buckets[key][t]+=1
    return dict(keys=len(buckets),mixed=sum(len(c)>1 for c in buckets.values()),
                min_wrong=sum(sum(c.values())-max(c.values()) for c in buckets.values()))


def encode(record):
    return json.dumps(record,sort_keys=True,separators=(",",":")).encode()


def serialize_splits(split):
    result=[]
    for parent in sorted(split):
        for tests,t in sorted(split[parent]):
            row=dict(parent=parent,present=[d for d,flag in tests if flag],
                     absent=[d for d,flag in tests if not flag],label=t)
            row["child"]=f.sha256(b"hcsn.feedback_split.v1\0"+encode(row)).hexdigest()
            result.append(row)
    return result


def load_splits(record,width):
    f.check(record["arm"]=="grow_pre" and record["authority"] is False and
            record["primary_weights_sha256"]==f.sha(D/"weights/feedback_cells.json"),"parent weights")
    split=defaultdict(set)
    for row in record["fields"][str(width)]:
        tests=tuple(sorted([(d,True) for d in row["present"]]+[(d,False) for d in row["absent"]]))
        t=row["label"]
        f.check(type(t) is int and 0<=t<width and len({d for d,_ in tests})==len(tests),"split")
        split[row["parent"]].add((tests,t))
    f.check(serialize_splits(split)==record["fields"][str(width)],"split encoding")
    return dict(split)


def evaluate(args,width,reference,engine,record):
    book=f.Registry(width)
    seen_trace={a:f.sha256() for a in ARMS}
    priors=[]; views=[]; y=[]; keys=[]; raw=[]; events=[]; revoked=set()
    post=defaultdict(set)
    roots={a:defaultdict(set) for a in ARMS}
    previous={a:[] for a in ARMS}
    splits={a:{} for a in ARMS}
    stats={a:[] for a in ARMS}
    support={a:Counter() for a in ARMS}
    conflicts=Counter({k:0 for k in ("raw","normalized","cues","cues_prior","frozen","new_primary")})
    for (key,texts,b,reveal),expected in zip(batches(args,width),reference["steps"],strict=True):
        before=book.compile(f.DEFAULT)
        v=[frozenset(f.cues(f.canonical(s))) for s in texts]
        current=[f.address(f.canonical(s)) for s in texts]
        fresh=[i for i,h in enumerate(current) if h not in book.observations]
        frozen={a:predict(width,v,b,before,splits[a],engine) for a in ARMS}
        # No current labels have reached any forward call above.
        t=reveal()
        old=len(y)
        book.observe(zip(texts,b,t,strict=True))
        after=book.compile(f.DEFAULT)
        raw.extend(texts); priors.extend(b); views.extend(v); y.extend(t); keys.extend(current)
        for i in range(old,len(y)):
            for d in views[i]:
                post[d].add(i)
        base_after,_,_=predict(width,views,priors,after,{})
        old_losses=[i for i in range(old) if previous["primary"][i]==y[i]!=base_after[i]]
        events.extend(old_losses)
        best=solver(views,y,keys,post)
        for i in old_losses:
            lost=views[i] & (before.keys()-after.keys())
            f.check(lost and all(before[a][0]==y[i] for a in lost),"source")
            revoked.update(lost)
            for a in ARMS:
                n,_=best(i,lost,a)
                support[a][min(4,n)]+=1
            other=[j for j in range(len(y)) if y[j]!=y[i]]
            conflicts["raw"]+=any(raw[j]==raw[i] for j in other)
            conflicts["normalized"]+=any(keys[j]==keys[i] for j in other)
            c=[j for j in other if views[j]==views[i]]
            conflicts["cues"]+=bool(c)
            same=[j for j in c if priors[j]==priors[i]]
            conflicts["cues_prior"]+=bool(same)
            conflicts["frozen"]+=any(y[j]==priors[j] for j in same)
            conflicts["new_primary"]+=any(y[j]==base_after[j] for j in same)
        for a in ARMS:
            online,prior_hits,pre=frozen[a]
            seen_trace[a].update(bytes(online))
            if a=="grow_pre":
                for j,parents in enumerate(prior_hits):
                    if parents and online[j]==t[j]:
                        roots[a][old+j].update(parents)
            pre.update(f.compare(t,b,online))
            pre["new_only"]=f.compare(*[[u[i] for i in fresh] for u in (t,b,online)])
            # Protect all non-baseline corrections ever made by this branch on the archive.
            # Recompute from scratch against every currently available feedback item.
            guards=defaultdict(set)
            for i,sources in roots[a].items():
                if base_after[i]!=y[i]:
                    n,r=best(i,sources,a)
                    if n>=f.DEFAULT:
                        parent,tests,target=r
                        guards[parent].add((tests,target))
            splits[a]=dict(guards)
            pred,hits,archive=predict(width,views,priors,after,splits[a])
            archive.update(f.compare(y,priors,pred))
            f.check(not archive["losses"] and not archive["conflicts"] and
                    all(q==p or q==true for p,q,true in zip(base_after,pred,y)),"archive interference")
            step=f.compare(y[:old],previous[a],pred[:old])
            if a=="primary":
                f.check(dict(shard=key,before_feedback=pre,new=len(after.keys()-before.keys()),
                    revoked=len(before.keys()-after.keys()),active=len(after),archive=archive,
                    previous_snapshot_on_previous_rows=step)==expected,"published trace or count mismatch")
            for j,parents in enumerate(hits):
                if parents:
                    f.check(pred[j]==y[j],"impure correction")
                    roots[a][j].update(parents)
            missed=[i for i in roots[a] if pred[i]!=y[i]]
            stats[a].append(dict(shard=key,pre=pre,missed=len(missed),
                max_tests=max([len(tests) for bag in guards.values() for tests,_ in bag] or [0]),
                pre_vs_primary=f.compare(t,frozen["primary"][0],online),
                guards=sum(map(len,guards.values())),old_loss=step["losses"],
                old_wins=step["wins"],archive_correct=archive["edited"],
                saved=sum(pred[i]==y[i] for i in old_losses),
                pre_to_post_loss=f.compare(t,online,pred[old:])["losses"]))
            previous[a]=pred
    record["fields"][str(width)]=serialize_splits(splits["grow_pre"])
    loaded=load_splits(json.loads(encode(record)),width)
    primary=read(D/"weights/feedback_cells.json")["fields"][str(width)]
    f.check(primary==book.compile(f.DEFAULT) and loaded==splits["grow_pre"] and
            predict(width,views,priors,primary,loaded)[0]==previous["grow_pre"],"weight roundtrip")
    summaries={}
    for a,rows in stats.items():
        def total(where):
            counts=Counter()
            for s in rows:
                counts.update(where(s))
            return dict(counts)
        pre=total(lambda s:{k:s["pre"][k] for k in reference["online"]})
        new_only=total(lambda s:s["pre"]["new_only"])
        if a=="primary":
            f.check(all(pre.get(k,0)==val for k,val in reference["online"].items()),"online")
            f.check(all(new_only.get(k,0)==val for k,val in
                        reference["online_distinct_from_past"].items()),"fresh")
        fill=lambda x:{k:x.get(k,0) for k in reference["online"]}
        summaries[a]=dict(online=fill(pre),fresh=fill(new_only),
            vs_primary=fill(total(lambda s:s["pre_vs_primary"])),
            online_trace=seen_trace[a].hexdigest(),last_archive_trace=digest(previous[a]),
            old_loss=sum(s["old_loss"] for s in rows),max_tests=max(s["max_tests"] for s in rows),
            final_missed=rows[-1]["missed"],
            pre_to_post_loss=sum(s["pre_to_post_loss"] for s in rows),
            saved_now=sum(s["saved"] for s in rows),
            saved_final_unique=sum(previous[a][i]==y[i] for i in set(events)),
            archive=rows[-1]["archive_correct"],final_guards=rows[-1]["guards"],
            direct_max_support_0_1_2_3_ge4=[support[a][n] for n in range(5)],
            steps=[(s["shard"],s["old_loss"],s["saved"],s["pre_vs_primary"]["wins"],
                    s["pre_vs_primary"]["losses"],s["guards"]) for s in rows])
    overall={k:collisions(seq,y) for k,seq in (("raw",raw),("normalized",keys),
        ("cues",views),("cues_prior",zip(views,priors)))}
    conflicts["final_cues"]=sum(any(views[j]==views[i] and y[j]!=y[i]
        for j in range(len(y))) for i in events)
    return dict(events=len(events),records=len(set(events)),distinct_texts=len({keys[i] for i in events}),
        implicated_parents=len(revoked),event_conflicts=conflicts,all_rows=overall,arms=summaries)


def main():
    p=argparse.ArgumentParser()
    for k in ("test","dev","more"):
        p.add_argument(k,type=Path)
    p.add_argument("--native",action="store_true",help="native HIA for every pre-feedback arm")
    p.add_argument("--weights",type=Path,help="write final grow_pre split to a new file")
    p.add_argument("--check-weights",type=Path,help="verify existing split byte for byte")
    args=p.parse_args()
    engine=f.h.CarryNative() if args.native else None
    ref=read(D/"results/feedback_cells.json")
    f.check(f.sha(Path(f.__file__))==ref["runner"] and f.DEFAULT==4,"runner mismatch")
    f.check(f.sha(D/"weights/feedback_cells.json")==ref["weights"],"primary bytes")
    record=dict(arm="grow_pre",minimum_distinct=f.DEFAULT,authority=False,
                primary_weights_sha256=ref["weights"],fields={})
    result={str(w):evaluate(args,w,ref["history"][str(w)],engine,record) for w in (7,64)}
    payload=encode(record)+b"\n"
    if args.check_weights:
        f.check(payload==args.check_weights.read_bytes(),"split weights differ")
    if args.weights:
        with args.weights.open("xb") as out:
            out.write(payload)
    result["split_weights_sha256"]=f.sha256(payload).hexdigest()
    result.update(pre_engine=engine.backend if engine else "selector",
        pre_calls=engine.calls if engine else 0,archive_engine="selector",
        step_columns=["shard","old_loss","saved_now","pre_wins_vs_primary","pre_loss_vs_primary","guards"])
    print(json.dumps(result,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
