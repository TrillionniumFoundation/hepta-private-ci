"""Previously scored source reused once. All answers are sealed before scoring."""
from collections import Counter,defaultdict
from pathlib import Path
from hashlib import sha256
import re,sys,argparse,json
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_state import run as R,safe as C,model as M,source as S,normalize as N
from context_transfer.model import need
from context_transfer.run import encoded
ORIGINAL='0b5f000656cc03ec8f00566c43df35e382e2253dd2a1f7785462ae299a40ac57'
BEFORE='1ff5ed1d41d07a1d2d67efa4202d5809db21e5bf7bfe4e1794514472250677c3'
PREVIOUS='aa4906ae933e34fc09dee03538e888b45c8790aaf5af7b779a5d0596a73a0f4f'
MODES=C.MODES


def check(pin):
    R.verify(ORIGINAL)
    for k,h in [('RESULTS',BEFORE),('DECISIONS',PREVIOUS)]:
        need(sha256((ROOT/(k+'.json')).read_bytes()).hexdigest()==h)
    files=('safe.py','supplement.py','REVIEW_PROTOCOL_ZH.md')
    digest=S.save('SECOND_LOCK',dict(original=ORIGINAL,results=BEFORE,decisions=PREVIOUS,
                  sha256={k:sha256((ROOT/k).read_bytes()).hexdigest() for k in files}),pin is None)
    need(pin is None or pin==digest)
    return digest


def classify(refs):
    # Weak and strict historical agreement. No label enters prediction.
    decisions=Counter()
    location=Counter()
    canonical=defaultdict(Counter)
    for past,x,f in refs:
        gold=S.gold(f)
        if not all(gold):
            continue
        decisions['n']+=1
        affirmed=any(a['act'] in ('AFFIRM','AFFIRM_INTENT','SELECT','ACCEPT_OFFER') for a in f['actions'])
        previous=past[-1] if past and past[-1]['speaker']=='SYSTEM' else {'frames':[],'utterance':''}
        if affirmed:
            decisions['assent']+=1
            if any(S.occurs(previous['utterance'],v) for v in gold[3]):
                decisions['assent_location_tokens']+=1
            if C.A.ACCEPT.search(x):
                decisions['lexical_assent']+=1
            acts=set()
            spans=False
            for h in previous['frames']:
                for a in h.get('actions',()):
                    if S.values([*a.get('values',()),*a.get('canonical_values',())])&S.values(gold[3]):
                        label=a['act']
                        need(re.fullmatch(r'[A-Z_]{2,32}',label))
                        acts.add(label+('_location' if a.get('slot')=='event_location' else '_other_field'))
                for v in h.get('slots',()):
                    if 'start' in v and S.norm(previous['utterance'][v['start']:v['exclusive_end']]) in S.values(gold[3]):
                        spans=True
            decisions['assent_location_span']+=int(spans)
            location.update(acts or ['no_action_value'])
        for i in (0,1):
            result=canonical[S.FIELDS[i]]
            matched=set()
            for t in (*past,{'frames':[f]}):
                for h in t['frames']:
                    for a in h.get('actions',()):
                        raw=a.get('values',[])
                        encoded_values=a.get('canonical_values',[])
                        if not S.values(raw)&S.values(gold[i]) or not encoded_values:
                            continue
                        for val in raw:
                            if S.norm(val) not in S.values(gold[i]):
                                continue
                            if S.norm(val) in S.values(encoded_values):
                                matched.add('identity')
                                continue
                            own=N.time(val) if i else N.absolute_date(val)
                            parsed=set()
                            for z in encoded_values:
                                if i:
                                    m=re.fullmatch(r'([01]?\d|2[0-3]):([0-5]\d)(?::00)?',z)
                                    if m:
                                        parsed.add('%02d:%s'%(int(m[1]),m[2]))
                                else:
                                    date=N.absolute_date(z)
                                    if date:
                                        parsed.add(date)
                            if own is None:
                                matched.add('no_external_anchor')
                            elif own in parsed:
                                matched.add('converted')
                            elif parsed:
                                matched.add('disagrees')
                            else:
                                matched.add('canonical_other_format')
            # These observations can overlap across utterances for the same state.
            result.update(matched or ['no_linked_action'])
    return dict(counts=decisions,linked_acts=location,canonical=canonical)


def summarize(refs,outputs):
    z={k:Counter() for k in MODES}
    q={k:defaultdict(Counter) for k in MODES}
    kinds={k:defaultdict(Counter) for k in MODES}
    for (past,x,f),out in zip(refs,outputs,strict=True):
        gold=S.gold(f)
        g='full' if all(gold) else 'partial' if S.target(f) else 'outside'
        turns=(*past,dict(utterance=x))
        metrics={}
        for mode,(active,rows) in out.items():
            item=z[mode]
            ready=bool(active and all(rows))
            item[g+'_routed']+=int(active)
            item[g+'_ready']+=int(ready)
            now={'ready':ready,'route':active}
            if g=='full':
                whole=ready
                for i,(row,wanted) in enumerate(zip(rows,gold,strict=True)):
                    slot=S.FIELDS[i]
                    if not row:
                        item['miss']+=1
                        continue
                    j,a,b,k,o,s,p=row
                    raw=turns[j]['utterance']
                    need(0<=j<len(turns) and 0<=a<b<=len(raw))
                    value='dontcare' if k=='wildcard' else raw[a:b]
                    hit=N.equiv(i,value,wanted) not in ('absent','mismatch')
                    item['right' if hit else 'wrong']+=1
                    kinds[mode][slot]['right' if hit else 'wrong']+=1
                    whole=whole and hit
                    bucket=q[mode][p]
                    bucket['n']+=1
                    bucket['hits']+=int(hit)
                now.update(exact=whole,bad=ready and not whole)
                item['exact']+=int(whole)
                item['bad']+=int(ready and not whole)
            metrics[mode]=now
        for mode,now in metrics.items():
            for field,b in now.items():
                d=int(b)-int(metrics['base'][field])
                z[mode][g+'_'+field+'_gain']+=int(d>0)
                z[mode][g+'_'+field+'_loss']+=int(d<0)
    for mode in MODES:
        item=z[mode]
        bins=q[mode]
        item['squared']=sum(a['hits']*(100-p)**2+(a['n']-a['hits'])*p**2 for p,a in bins.items())
        item['absolute']=sum(abs(100*a['hits']-p*a['n']) for p,a in bins.items())
    return dict(by=z,bins=q,fields=kinds)


def run(data,prior,pin,collect):
    check(pin)
    previous=json.loads((ROOT/'DECISIONS.json').read_bytes())['panels']
    oldreport=json.loads((ROOT/'RESULTS.json').read_bytes())['panels']
    sealed={}
    out={}
    for name,(inputs,labels) in data.items():
        earlier=sha256()
        audit=sha256()
        predictions=[]
        for j,((hist,x),old) in enumerate(zip(inputs,prior[name],strict=True)):
            v=M.run(hist,x,old)
            earlier.update(encoded(v))
            z=C.prediction(hist,x,old,v)
            if j%233==0:
                check_value=C.review(hist,x)
                need((check_value['task']==4,check_value['fields'])==z['revised'])
                need(not check_value['executed'] and check_value['authority']=='DENY_ALL')
            predictions.append(z)
            audit.update(encoded(z))
        need(earlier.hexdigest()==previous[name]['digest'])
        out[name]=(labels,predictions)
        sealed[name]=dict(n=len(inputs),digest=audit.hexdigest())
        print('compared',name,len(inputs),flush=True)
    check(pin)
    saved=S.save('SECOND_DECISIONS',dict(lock=pin,panels=sealed),collect)
    all_rows=[sum((list(v[i]) for v in out.values()),[]) for i in range(2)]
    summaries={k:summarize(*v) for k,v in out.items()}
    summaries['all']=summarize(*all_rows)
    for n,p in summaries.items():
        before=oldreport[n]['arms']['edited']
        b=p['by']['base']
        for a,c in [('exact','full_exact'),('bad','full_wrong'),('right','full_correct_slots'),
                    ('wrong','full_wrong_slots'),('miss','full_missing_slots'),
                    ('partial_ready','partial_ready'),('outside_ready','outside_ready'),
                    ('outside_routed','outside_routed')]:
            need(b.get(a,0)==before.get(c,0))
    check(pin)
    S.save('SECOND_RESULTS',dict(lock=pin,decisions=saved,provenance=classify(all_rows[0]),panels=summaries),collect)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    p.add_argument('--collect',action='store_true')
    a=p.parse_args()
    check(a.lock)
    data,want=S.get(a.data)
    S.profile(data,False)
    run(data,S.old(data,want),a.lock,a.collect)
