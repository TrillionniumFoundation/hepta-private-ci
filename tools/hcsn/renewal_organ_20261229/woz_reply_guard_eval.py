"""Well-formed counterfactual sentence swaps, all within the same domain,
language and explicit dialogue action. Includes roundtrip valid positives.
"""
from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
import woz_reply as gen
import woz_reply_guard as guard
import woz_reply_ref as ref
import woz_reply_parse as inv
from woz_reply_book import verify,check,key


def main():
    verify()
    engine=gen.h.CarryNative()
    groups={}
    totals=Counter()
    digest=sha256()
    for d,sample,codes,a,b in ref.snapshots():
        for l in ref.LANGS:
            for act in ref.ACTS:
                text=gen.reply(a,d,act,l,previous=b,engine=engine)
                if text is None:
                    totals['abstention']+=1
                    totals['abstention_not_admitted']+=int(not guard.supports(text,a,d,act,l,previous=b))
                    continue
                groups.setdefault((d,l,act),[]).append((a,b,text,inv.parse(text)))
    for (d,l,act),rows in groups.items():
        for i,(a,b,text,expected) in enumerate(rows):
            check(expected==ref.expected(a,b,d,act,l),'positive meaning')
            totals['positive']+=1
            totals['positive_accepted']+=int(guard.supports(text,a,d,act,l,previous=b))
            for j in range(1,len(rows)):
                other=rows[(i+j)%len(rows)]
                if other[3]!=expected:
                    break
            check(other[3] and other[3]!=expected,'different meaning')
            wrong=other[2]
            totals['counterfactual']+=1
            totals['syntax_accepted']+=int(inv.parse(wrong) is not None)
            totals['counterfactual_rejected']+=int(not guard.supports(wrong,a,d,act,l,previous=b))
            digest.update(key((d,l,act,text,wrong,a,b)).encode())
    # Same selected service and snapshots do not prove their own provenance.
    # If an upstream substitution changes the message AND its support together,
    # the guard accepts a consistent pair.
    one={'train-bookpeople':'1'}
    two={'train-bookpeople':'2'}
    wrong=gen.reply(two,'train','confirm','en',engine=engine)
    mismatch=guard.supports(wrong,one,'train','confirm','en')
    consistent=guard.supports(wrong,two,'train','confirm','en')
    check(not mismatch and consistent,'scope of guard')
    print(json.dumps(dict(counts=dict(totals),digest=digest.hexdigest(),backend=engine.backend,
                     native_calls=engine.calls,weights=gen.PIN,
                     matched_but_substituted_snapshot_accepted=consistent,
                     pins={p.name:sha256(p.read_bytes()).hexdigest() for p in (Path(__file__),Path(guard.__file__))}),
                     sort_keys=True,indent=2))


if __name__=='__main__':
    main()
