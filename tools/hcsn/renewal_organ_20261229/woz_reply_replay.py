"""Measure decoded, bilingual rendering versus the frozen visible parent and actual references."""
from hashlib import sha256
from collections import Counter
from pathlib import Path
import json,sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
import woz_mask as m
import woz_reply as gen
import woz_reply_guard as guard
import woz_reply_ref as ref
import woz_reply_parse as reader

need=m.need


def emit(split,root,e):
    prev=None
    records=[]
    seen={}
    counts=Counter()
    uid_hash=sha256()
    flow=sha256()
    for uid,first,line,earlier in m.messages(split,root):
        if first:
            model=m.c.Circuit(e)
            prev={}
        uid_hash.update(uid.encode())
        visible=model.turn(line,earlier)['system']
        changed=[]
        for service,fields in ref.SERVICES.items():
            before={k:prev[k] for k in fields if k in prev}
            after={k:visible[k] for k in fields if k in visible}
            if before==after:
                continue
            counts["service_changes"]+=1
            for action in ref.ACTS:
                paired=[]
                for lang in ref.LANGS:
                    key=service,action,lang,tuple(sorted(after.items())),tuple(sorted(before.items()))
                    if key not in seen:
                        text=gen.reply(visible,service,action,lang,previous=prev,engine=e)
                        seen[key]=text
                    text=seen[key]
                    parsed=reader.parse(text) if text else None
                    need(parsed==ref.expected(visible,prev,service,action,lang),"snapshot")
                    if text:
                        need(guard.supports(text,visible,service,action,lang,previous=prev),"guard")
                        counts["rendered"]+=1
                        counts[lang]+=1
                    else:
                        counts["silent"]+=1
                    paired.append(parsed["items"] if parsed else {})
                    flow.update(m.obs.chars([uid,service,action,lang,text]))
                need(paired[0]==paired[1],"language disagreement")
                if action=="confirm":
                    need({k:v[1] for k,v in paired[0].items()}==after,"confirm")
                    changed.append((service,after))
        records.append((uid,visible,changed))
        prev=visible
    tag='extra' if split=='extra' else 'previous'
    seal=json.loads((ROOT/f'results/woz_mask_{tag}.json').read_bytes())[split]
    need(uid_hash.hexdigest()==seal["uids"] and m.digest([v for _,v,_ in records])==seal["sha"]["system"],"parent")
    return records,dict(counts=counts,users=len(records),distinct_calls=len(seen),digest=flow.hexdigest())


def run(root):
    e=m.h.CarryNative()
    results={}
    for split in ("dev","test","extra"):
        old=e.calls
        rows,summary=emit(split,root,e)
        import woz_grade as score
        entries=m.META['files'] if split=="extra" else score.plan(split)
        gold=(x for group in score._corpus(root,entries) for x in group)
        c=Counter()
        for (uid,visible,changed),(rid,g) in zip(rows,gold,strict=True):
            need(uid==rid,"reference order")
            for domain,snap in changed:
                if not snap:
                    c["empty_confirmation_omitted"]+=1
                    continue
                truth={k:g[k] for k in ref.SERVICES[domain] if k in g}
                c["confirmed_scopes"]+=1
                c["scope_exact"]+=int(snap.keys()==truth.keys() and all(snap[k] in truth[k] for k in snap))
                for k,v in snap.items():
                    c["values_rendered"]+=1
                    c["absent_from_reference" if k not in truth else "wrong" if v not in truth[k] else "matched"]+=1
                c["omitted_reference_keys"]+=len(truth.keys()-snap.keys())
        results[split]=dict(**summary,conditional_reference=c,calls=e.calls-old)
    return dict(replay=results,source="system",external_actions=0,training=False)


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
