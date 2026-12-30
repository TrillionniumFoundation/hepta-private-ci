"""Replay the locked panel and audit later turns without giving the model the history."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse,json,sys

ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from context_transfer import packed as P
from context_transfer import run as R
from context_transfer import model as M
from context_transfer import source as S
from context_transfer import score
from context_transfer.model import need


def collect(dialogues):
    rows=defaultdict(list)
    for index,dialogue in enumerate(dialogues):
        earlier=set()
        responded=set()
        for j,t in enumerate(dialogue['turns']):
            if t['speaker']!='USER':
                continue
            current=[(f['service']+'.'+f['state']['active_intent'],f)
                     for f in t['frames'] if f['state']['active_intent']!='NONE']
            if len(t['frames'])==len(current)==1:
                name,f=current[0]
                if earlier and name not in earlier:
                    rows['switch'].append((index,j,t['utterance'],f))
                if name in ('Calendar_1.AddEvent','Alarm_1.AddAlarm') and name in earlier:
                    if f.get('slots') and name not in responded:
                        rows['response'].append((index,j,t['utterance'],f))
                        responded.add(name)
            earlier.update(k for k,_ in current)
    return rows


def source_rows(folder):
    """Tap only the already verified in-memory objects, then reproduce both old receipts."""
    controls=json.loads((ROOT/'CONTROL.json').read_bytes())
    need(sha256((ROOT/'CONTROL.json').read_bytes()).hexdigest()==P.CTRL)
    R.verify(P.PIN)
    prior=M.exclude(folder)
    need(len(prior)==controls['excluded_keys'])
    seen=set()
    parents=M.A.compact()
    summaries,pending,secondary={},{},{}
    opener,load=S.build_opener,S.load
    def relay(item):
        digest,records=load(item)
        if '/dialogues_' in item[0]:
            secondary[item[0]]=collect(records)
        return digest,records
    S.build_opener,S.load=P.Transfer,relay
    try:
        for split,items in S.manifest().items():
            summaries[split],pending[split]=R.infer(split,items,parents,prior,seen)
            print('matched input',split,len(pending[split]),flush=True)
    finally:
        S.build_opener,S.load=opener,load
    d=R.record('DECISIONS',dict(lock=P.PIN,control=P.CTRL,panels=summaries,arms=M.NAMES,
                                authority='DENY_ALL',executed=False),'verify')
    reports={k:score.score(v) for k,v in pending.items()}
    R.record('RESULTS',dict(lock=P.PIN,decisions=d,panels=reports,
                            authority='DENY_ALL',executed=False),'verify')
    return pending,secondary,prior|seen,parents


def propose(secondary,exclude,parents):
    reports,pending={},{}
    for kind in ('switch','response'):
        for split in ('test','train'):
            name=kind+'_'+split
            raw=[]
            h=sha256()
            count=0
            for path,batch in sorted(secondary.items()):
                if not path.startswith(split+'/'):
                    continue
                for i,j,text,f in batch[kind]:
                    count+=1
                    key=M.key(text)
                    if not key or key in exclude:
                        continue
                    exclude.add(key)
                    p=M.predict(text,parents)
                    out={v:M.params(v,text) for v in sorted(set(p)) if v>=0}
                    h.update(R.encoded([path,i,j,p,out]))
                    raw.append((text,f,p,out))
            reports[name]=dict(eligible=count,unique=len(raw),decisions=h.hexdigest())
            pending[name]=raw
    return reports,pending


def group(name):
    if name in M.SPEC['actions']:
        return name.split('.')[-1]
    if name.startswith('Events_'):
        return 'ticketing' if name.endswith('.BuyEventTickets') else 'public_events'
    if name.endswith('.BookAppointment') or name.endswith('.ScheduleVisit'):
        return 'external_appointments'
    return 'other'


def cause(y,p,gold,got):
    if y<0:
        return 'false_accept' if p>=0 else 'correct_refusal'
    if p<0:
        return 'missed'
    if p!=y:
        return 'wrong_action'
    if gold==got:
        return 'exact'
    if got<gold:
        return 'missing'
    if got>gold:
        return 'extra'
    if Counter(a[0] for a in gold)==Counter(a[0] for a in got):
        return 'offset'
    return 'mixed'


def diagnosis(raw):
    result={}
    for arm,d in enumerate(M.NAMES):
        if d not in ('child','compact'):
            continue
        grouped=defaultdict(Counter)
        general=defaultdict(Counter)
        fp=defaultdict(Counter)
        for text,f,pred,out in raw:
            name=f['service']+'.'+f['state']['active_intent']
            y=M.SPEC['actions'].get(name,-1)
            g=group(name)
            p=pred[arm]
            has='explicit' if f.get('slots') else 'empty'
            gold=score.tagged(text,f) if y>=0 else set()
            got=set(out.get(p,((),))[0])
            c=cause(y,p,gold,got)
            grouped[g+'_'+has][c]+=1
            general[('domain_' if y>=0 else 'outside_')+has][c]+=1
            if c=='false_accept':
                fp[g][M.LABELS[p]]+=1
        need(len(raw)==sum(sum(x.values()) for x in grouped.values())==
             sum(sum(x.values()) for x in general.values()))
        result[d]=dict(details=grouped,general=general,accepted_as=fp)
    return result


def check(pin):
    raw=(ROOT/'SECOND_LOCK.json').read_bytes()
    need(sha256(raw).hexdigest()==pin)
    for fn,d in json.loads(raw)['sha256'].items():
        need(sha256((ROOT/fn).read_bytes()).hexdigest()==d)
    R.verify(P.PIN)


def run(folder,pin,mode):
    check(pin)
    primary,secondary,excluded,parents=source_rows(folder)
    dg,panels=propose(secondary,excluded,parents)
    check(pin)
    stamp=R.record('SECOND_DECISIONS',dict(lock=pin,arms=M.NAMES,panels=dg,
                                          authority='DENY_ALL',executed=False),mode)
    reviews={}
    for k,raw in {**primary,**panels}.items():
        reviews[k]=diagnosis(raw)
    result={}
    for k,raw in panels.items():
        if not raw:
            result[k]=dict(n=0)
            continue
        result[k]=score.score(raw)
        for d,review in reviews[k].items():
            values=review['general']
            m=result[k]['relative_field'][d]
            need(m['false']==sum(values.get('outside_'+a,{}).get('false_accept',0)
                                 for a in ('empty','explicit')))
            need(result[k]['slots']['tasks'].get(d,{}).get('exact_nonempty',0)==
                 values.get('domain_explicit',{}).get('exact',0))
    check(pin)
    R.record('SECOND_RESULTS',dict(lock=pin,decisions=stamp,panels=result,diagnosis=reviews,
                                   authority='DENY_ALL',executed=False),mode)


if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('data',type=Path)
    a.add_argument('--lock',required=True)
    a.add_argument('--collect',action='store_true')
    args=a.parse_args()
    run(args.data,args.lock,'collect' if args.collect else 'verify')
