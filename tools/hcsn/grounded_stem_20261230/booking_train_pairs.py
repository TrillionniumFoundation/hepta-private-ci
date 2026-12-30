"""Recheck the two bilingual training policies at every step. Do not export text."""
from pathlib import Path
from collections import Counter
from fractions import Fraction
import hashlib,json,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import bitod_eval as ev
need=ev.require

def label(p,q):
    if not p['commit']:
        return 'omitted' if q else 'inactive'
    if q is None:
        return 'early'
    if not all(v is ev.UNRESOLVED or ev.identical(k,v,p[k]) for k,v in q.items()):
        return 'wrong'
    if ev.UNRESOLVED in q.values():
        return 'unresolved'
    return 'exact'

def run(cache,private):
    seal=(HERE/'booking_train_seal1.json').read_bytes()
    pin=hashlib.sha256(seal).hexdigest()
    need(pin=='a2bb908ebafbd3aa2c564ff6e61a313bf2420eeb87fdd1920ff244de8ba06dfc','sealed replay')
    archived=json.loads((private/'all.score').read_bytes())
    need(archived['predictions']==pin and archived['split']=='train','score')
    actual=json.loads(seal)
    report={}
    allpairs=Counter()
    for lang,limit in [('en',2361),('zh',2268)]:
        rec=actual['reports'][lang]
        psrc,docs=ev.dataset(cache/(lang+'_train.json'),limit)
        n=len(docs)
        stats=json.loads((HERE/f'booking_train1_{lang}.json').read_bytes())
        need(stats==dict(predictions=pin,results=archived['results'][lang],device_actions=0,
                         split='train',language=lang),'score extraction')
        need(len(set(t['input_sha256'] for t in rec.values()))==1,'different inputs')
        rows={}
        for key,d in rec.items():
            source=(private/(lang+'_'+key+'.jsonl')).read_bytes()
            need(hashlib.sha256(source).hexdigest()==d['prediction_sha256'] and
                 len(source.splitlines())==d['rows'] and d['source']==psrc and d['dialogues']==n and
                 d['authority']=='DENY_ALL','private predictions')
            if key in ('first','primary'):
                rows[key]=iter(map(json.loads,source.splitlines()))
        del source
        counters=Counter()
        for _,q,_ in ev.references(docs):
            f,s=[next(rows[k]) for k in ('first','primary')]
            ev.clean(f)
            ev.clean(s)
            need((f==s) or (f['commit'] and not s['commit'] and
                  all(f[k]==s[k] for k in f if k not in ('commit','reply'))),'changed payload')
            pair=label(f,q)+'>'+label(s,q)
            counters[pair]+=1
        del docs
        need(all(next(stream,None) is None for stream in rows.values()),'extra observations')
        for i,key in enumerate(('first','primary')):
            scores=stats['results'][key]['by_group']['all']
            for cls,g in [('exact','timely_exact_request'),('wrong','timely_wrong_arguments'),
                          ('omitted','omitted_call'),('early','early_or_extra_call'),
                          ('unresolved','timely_possible_unresolved')]:
                need(sum(v for k,v in counters.items() if k.split('>')[i]==cls)==scores[g],g)
        report[lang]=dict(dialogues=n,rows=counters.total(),pairs=counters)
        allpairs.update(counters)
    loss=allpairs['exact>omitted']
    gain=allpairs['wrong>omitted']
    need(gain>0 and loss>0,'trade-off')
    return dict(by_language=report,pooled=allpairs,rows=allpairs.total(),
                cost_ratio=str(Fraction(loss,gain)),device_actions=0,production=False)

if __name__=='__main__':
    print(json.dumps(run(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True))
