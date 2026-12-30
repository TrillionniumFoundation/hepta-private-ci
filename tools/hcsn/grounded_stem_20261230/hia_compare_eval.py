"""Streaming score, original-policy parity and ablations. No training or external datasets."""
from collections import defaultdict
from pathlib import Path
from hashlib import sha256
from time import monotonic_ns
import sys,json
import turn_policy as p
if __package__:
    from . import hia_compare as m
else:
    import hia_compare as m
np,c=m.np,m.c
HERE=Path(__file__).resolve().parent
need=c.need


def file_hash(p):
    return sha256(p.read_bytes()).hexdigest()


def pins():
    data={"turn_policy.py":"98f00be3c451ae01e195b404d49d50ac2a4e7a78300ce9b8f9c547ceae22f8e8",
          "causal_transformer.py":"a1691f5f39192a9da5ff31d21ebb2027fe3526d4875d891318b6e4eebf809eaf",
          "causal_transformer.md":"99138789e15037b9b4118b6d589b3a60257b2d935b37782a748519274069a4dc",
          "hia_action.py":"89a39bb827b5b4c483d64ff25f4a1ef2849dc587cd33b543fb8e4a44dacffc0d",
          "turn_roles.py":"5363ad4fd1cd8918e52b04f36c54fa8ae1c593bc2204165e4c2f76be69c0ba8b",
          "turn_clock.py":"92a5b6027c2e5320553f40061488e823bcadb22577df0ed6920f9f3746cb73e2",
          "turn_events.py":"3e817a21987669815e18fe2245474ab7fd55f8dd08ae75165249dc6129680492",
          "turn_role_physical.json":"3dd98824b3404d94dc1ead6cf80a7f43f0a7ab6588c05c6e59d55c909eecfb30",
          "hia-vm-sources.sha256":"36bd0fbede185258591a3f4e38038729dd88c084b7f0074f9b0cdfcba8a7ba48"}
    root=Path(p.__file__).resolve().parent
    for k,expected in data.items():
        need(file_hash(root/k)==expected,"policy source")
    vm=Path(sys.modules["hepta.hia_program"].__file__).resolve().parents[1]
    for line in (root/"hia-vm-sources.sha256").read_text().splitlines():
        digest,key=line.split()
        need(file_hash(vm/key)==digest,"interpreter identity")
    return data


def events(items):
    packs=defaultdict(list)
    for i,x in enumerate(items):
        packs[len(x[3])].append(i)
    for time,ids in sorted(packs.items()):
        x=m.encode([items[i] for i in ids])
        need(x.shape==(len(ids),time,32) and not x[:,:,22:].any(),"visible input")
        yield ids,x


def reference(items):
    result={mode:[] for mode in ("theta","single","recent")}
    for _,_,domain,sequence,_ in items:
        words=[c.words(e) for e in sequence]
        need(words[-1][0]=="USER","terminal user")
        for mode in result:
            d=p.evaluate(words[:-1],words[-1][1],c.DOMAINS[domain],mode)
            if d["commit"]:
                h,u=map(int,d["time"].split(":"))
                result[mode].append(h*60+u)
            else:
                result[mode].append(-1)
    return result


def score(prediction,items):
    groups=defaultdict(list)
    for i,(kind,gap,domain,sequence,label) in enumerate(items):
        groups["all"].append(i)
        groups[kind].append(i)
        if kind!="identity":
            groups["main"].append(i)
            groups["gap_"+str(gap)].append(i)
            groups["positive" if label>=0 else "negative_label"].append(i)
    counts={}
    for k,ids in groups.items():
        keep=sum(prediction[i]==items[i][-1] for i in ids)
        wrong=sum(prediction[i]>=0 and prediction[i]!=items[i][-1] for i in ids)
        miss=len(ids)-keep-wrong
        counts[k]=[int(keep),int(wrong),int(miss)]
    return counts


def parameter_summary(w):
    return {name:dict(shape=list(a.shape),nonzero=int(np.count_nonzero(a)),digest=sha256(a.tobytes()).hexdigest())
            for name,a in w.items()}


def score_all(items,w):
    labels={mode:np.full(len(items),-2,np.int32) for mode in m.ARM}
    inputs=sha256()
    before=monotonic_ns()
    for ids,x in events(items):
        inputs.update(x.tobytes())
        for mode in m.ARM:
            out,stored,_=m.run(x,mode,w)
            need(np.all(out[:,:-1]==-1),"early commit")
            labels[mode][ids]=out[:,-1]
            if mode in ("kv","kv8"):
                need(stored==384*(1+(x.shape[1] if mode=="kv" else min(m.PAST,x.shape[1]))),"cache")
    elapsed=monotonic_ns()-before
    labels={k:x.tolist() for k,x in labels.items()}
    oracle=reference(items)
    for mode,truth in oracle.items():
        if labels[mode]!=truth:
            i=next(i for i,v in enumerate(labels[mode]) if truth[i]!=v)
            raise ValueError(("frozen policy mismatch",mode,i,truth[i],labels[mode][i]))
    need(labels["theta"]==labels["split_theta"] and labels["recent"]==labels["replace"]==labels["kv"],
         "separated content")
    return dict(predictions={k:c.fp(x) for k,x in labels.items()},
                counts={k:score(x,items) for k,x in labels.items()},inputs=inputs.hexdigest(),
                policy={k:c.fp(x) for k,x in oracle.items()},elapsed_ns=elapsed)


def controls(items,w):
    # One bounded subset for expensive intervention runs. All classifier outputs still streamed.
    short=[row for row in items if row[0]!="identity" and row[1]<=16]
    arms=("unordered","no_owner","no_minute","no_echo","no_ffn","mask_payload","fp64","full")
    labels={k:np.full(len(short),-2,np.int32) for k in arms}
    short_max=0.
    future_max=0.
    prefixes=0
    for ids,x in events(short):
        full,_,base=m.attention(x,w,trace=True)
        labels["full"][ids]=full[:,-1]
        for mode in arms[:-1]:
            inp=x
            weights=w
            if mode=="fp64":
                weights=m.weights("<f8")
                inp=x.astype("<f8")
            elif mode=="mask_payload":
                inp=x.copy()
                inp[:,:,11:22]=0
            else:
                weights=m.weights(ablation=mode)
            out,_,raw=m.attention(inp,weights,trace=True)
            labels[mode][ids]=out[:,-1]
            if mode=="fp64":
                short_max=max(short_max,float(np.max(np.abs(base-raw))))
                need(np.array_equal(full,out),"numeric decision")
        cut=max(1,x.shape[1]//2)
        modified=x.copy()
        modified[:,cut:]=modified[::-1,cut:]
        modified[:,cut:,11:22]*=-1
        _,_,other=m.attention(modified,w,trace=True)
        future_max=max(future_max,float(np.max(np.abs(other[:,:cut]-base[:,:cut]))))
        prefixes+=len(ids)*cut
    need(future_max==0.,"causal test")
    return dict(rows=len(short),scores={k:score(x.tolist(),short)["all"] for k,x in labels.items()},
                earlier_positions=prefixes,future_max=future_max,float_max=short_max)


def main():
    frozen=pins()
    items=list(c.suite())
    w=m.weights()
    need(len({tuple(row[3][-18:]) for row in items if row[0]=="identity"})==1,"same suffix")
    need(len({row[-1] for row in items if row[0]=="identity"})==1441,"all labels")
    result=score_all(items,w)
    return dict(schema="hia.compare.v1",pins=frozen,code={k:file_hash(HERE/k) for k in
             ("hia_compare.py","hia_compare_cases.py","hia_compare_eval.py")},rows=len(items),suite=c.fp(items),
             events=sum(len(x[3]) for x in items),parameters=parameter_summary(w),score=result,controls=controls(items,w),
             python=sys.version.split()[0],numpy=np.__version__,real_dialogues=0,production=False,
             device_actions=0,physical_trunk_rerun=False)


if __name__=="__main__":
    print(json.dumps(main(),sort_keys=True,indent=2))
