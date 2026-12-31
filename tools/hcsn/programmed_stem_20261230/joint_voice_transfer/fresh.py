"""Post-freeze replication. Rebuild each arm with an empty excitation cache."""
from pathlib import Path
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from trial import (load_page,model,branch,Full,MAIN,EXTRA,clauses,natural,
                   require,metrics,summarize,np)


def emitted(e,refs):
    h=hashlib.sha256()
    vals=[]
    for ref in refs:
        pcm=e.render(ref)
        h.update(len(pcm).to_bytes(4,'little')+pcm.tobytes())
        vals.append(summarize(pcm))
    return dict(hash=h.hexdigest(),signal=np.mean(vals,0).round(4).tolist())


def compare(page,status,days):
    out={}
    for name,refs,variants,saved in [('status',clauses(),MAIN,status),('days',natural(),EXTRA,days)]:
        verified={}
        for v in variants:
            e=model(load_page(page),v)
            expected=saved['items'][v]
            p=emitted(e,refs)
            verified[v]=p['hash']==expected['hash'] and p['signal']==expected['signal']
            require(verified[v]==(v!='compact'))
        out[name]=verified
    unchanged=model(load_page(page),'page')
    unchanged.fast=True  # Exactly the short pause schedule, retain all original phone lengths.
    ref=status['items']['compact']
    fresh=emitted(unchanged,clauses())
    require(fresh['hash']==ref['hash'] and fresh['signal']==ref['signal'])
    return out


def correct(page,status,days):
    arms=compare(page,status,days)
    head=load_page(page)
    cold=branch(head,'compact',clauses(),Full(),None)
    require(cold['hash']!=status['items']['compact']['hash'])
    require(cold['hash']==emitted(model(load_page(page),'compact'),clauses())['hash'])
    return dict(recreated_empty=arms,short_gaps_only_match=True,compact_uncached=cold)


if __name__=='__main__':
    status=json.loads((HERE/'STATUS.json').read_text())
    days=json.loads((HERE/'DAYS.json').read_text())
    print(json.dumps(correct(Path(sys.argv[1]),status,days),sort_keys=True,indent=1))
