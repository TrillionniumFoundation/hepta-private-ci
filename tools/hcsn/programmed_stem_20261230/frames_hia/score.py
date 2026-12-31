"""Score a separately sealed prediction stream. No inference or post-scoring model edits."""
from pathlib import Path
from fractions import Fraction
from collections import Counter
from decimal import Decimal
import json,re,sys
from hashlib import sha1,sha256

HERE=Path(__file__).resolve().parent
def sha(b):return sha256(b).hexdigest()
def pack(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def numeric(x):
    if type(x)!=list or len(x)!=1 or type(x[0]) not in (int,float,str):return None
    if type(x[0]) is str and not re.fullmatch(
            r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?',x[0].strip()):return None
    v=Decimal(str(x[0]))
    return Fraction(v) if v.is_finite() else None


def judge(value,label,tolerant):
    if value is None:return '-'
    tolerance=Fraction(1,1000000) if tolerant else 0
    return 'Y' if label is not None and abs(Fraction(value)-label)<=tolerance else 'X'


def counts(states):
    c=Counter(states)
    return dict(n=len(states),right=c['Y'],wrong=c['X'],silent=c['-'],utility=c['Y']-4*c['X'])


def all_grades(record,labels,official,full):
    primary=[v[0] for v in record['events']]
    values={'finite':primary,**record['alternatives']}
    n=len(labels)
    assert all(len(v)==n for v in values.values()) and len(record['receipts'])==n
    cohort={
        'all':list(range(n)),
        'multi_planned':[i for i,(k,_) in enumerate(record['receipts']) if k>1],
        'multi_executed':[i for i,(_,_,log) in enumerate(record['events']) if len(log)>1],
        'multi_emitted':[i for i,(a,_,log) in enumerate(record['events']) if len(log)>1 and a is not None],
    }
    states={k:[judge(v,y,True) for v,y in zip(xs,labels,strict=True)] for k,xs in values.items()}
    exact={k:[judge(v,y,False) for v,y in zip(xs,labels,strict=True)] for k,xs in values.items()}
    assert counts(states['finite'])==official
    result={}
    for subset,indices in cohort.items():
        if not full and subset not in ('all','multi_planned'):continue
        report={}
        for k in values:
            if not full and k not in ('finite','rational'):continue
            core=counts([states[k][i] for i in indices])
            strict=counts([exact[k][i] for i in indices])
            types=Counter()
            for i in indices:
                value=values[k][i]
                if value is None:continue
                f=Fraction(value)
                kind='integer' if f.denominator==1 else 'finite' if (10**63)%f.denominator==0 else 'other'
                types[kind]+=1
            item=dict(**core,forms=types)
            if full or strict!=core:item['strict']=strict
            if k!='finite':
                pairs=Counter(states['finite'][i]+states[k][i] for i in indices)
                arising=Counter(record['receipts'][i][1]+':'+states[k][i] for i in indices
                                if primary[i] is None and values[k][i] is not None)
                distinct=sum(Fraction(primary[i])!=Fraction(values[k][i]) for i in indices
                             if primary[i] is not None and values[k][i] is not None)
                assert not distinct
                item.update(transitions=pairs,additional_by_reason=arising,different_shared_values=distinct)
            report[k]=item
        result[subset]=report
    return result


def check(paths,stream,receipt):
    spec=json.loads(receipt.read_bytes())
    for name,d in spec['source'].items():assert sha((HERE/name).read_bytes())==d
    buf=stream.read_bytes()
    assert sha(buf)==spec['sealed']
    fresh=json.loads(buf)
    assert fresh['input']==spec['input']
    old=(paths/'pred').read_bytes()
    report=json.loads((HERE.parent/'story_frames/SCORED.json').read_bytes())
    assert sha(old)==report['sealed']
    locked=json.loads(old)
    assert locked['report']['input']==fresh['input']
    assert set(fresh['arms'])==set(locked['events'])
    matched={}
    for arm,data in fresh['arms'].items():
        records=locked['events'][arm]
        assert sha(pack(records))==locked['report']['arms'][arm]['stream']==spec['arms'][arm]['events']
        assert data['events']==records
        matched[arm]=len(records)
    # Only now inspect the score field.
    raw=(paths/'aggregate.json').read_bytes()
    assert len(raw)==598951 and sha1(b'blob 598951\0'+raw).hexdigest()=='23ee9f8525a080a010174a06f421c2da8f3160bd'
    rows=json.loads(raw)
    assert sha(pack([row['sQuestion'] for row in rows]))==fresh['input']
    labels=[numeric(row.get('lSolutions')) for row in rows]
    assert len(labels)==spec['size']
    arms={arm:all_grades(data,labels,report['all']['scores'][arm],arm=='main')
          for arm,data in fresh['arms'].items()}
    print(json.dumps(dict(n=spec['size'],absent_label=labels.count(None),input=spec['input'],
        old_stream=sha(old),new_stream=sha(buf),exact_event_matches=matched,arms=arms),
        sort_keys=True,indent=1))


if __name__=='__main__':
    if not __debug__:raise RuntimeError("checks required")
    check(*(Path(v) for v in sys.argv[1:]))
