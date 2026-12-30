"""First read of the class columns occurs only after both sources have committed predictions."""
from collections import Counter
import json
from pathlib import Path
import reader as H
import sensor as S
import reference as R
from calendar_form.contract import canonical,envelope,require

ROOT=S.ROOT
METRICS=('nearest','repeat','zero','forecast')
GROUPS=('seventh','complete')


def labels(source,home):
    y=[int(row.rsplit(b',',1)[1]) for row in S.raw_lines(source,home)]
    require(all(0<=v<10 for v in y))
    return y


def evaluate(answers):
    out={}
    for name in METRICS:
        values=[(t,d[name]) for t,d in answers]
        hit=sum(t==p for t,p in values)
        refused=sum(p<0 for t,p in values)
        n=len(values)
        out[name]=dict(n=n,correct=hit,error=n-hit-refused,refused=refused,
                       true_nine=sum(t==9 for t,p in values),nine_rejected=sum(t==9 and p<0 for t,p in values))
    changed=[(d['forecast'],d['repeat'],d['nearest'],t) for t,d in answers]
    out['comparisons']=dict(
        vs_repeat=sum(f!=s for f,s,q,t in changed),
        lost_correct=sum(f!=t and q==t for f,s,q,t in changed),
        gained_correct=sum(f==t and q!=t for f,s,q,t in changed),
        withheld_wrong=sum(f<0 and q!=t for f,s,q,t in changed),
        missed_after_correct=sum(f<0 and q==t for f,s,q,t in changed))
    return out


def decisions(index,codes,panel):
    direct=R.bit_word(codes[index])
    previous=R.bit_word(codes[index-1])
    return dict(nearest=direct,repeat=direct if direct==previous and direct<9 else -1,
                zero=-1,forecast=R.eligible(panel[index]))


def group(rows):
    return {stage:evaluate([(p['truth'],p[stage]) for p in rows]) for stage in GROUPS}


def published(packet):
    answers=packet['cases']
    for case in answers:
        R.check_window(case['stream'])
        stream=case['stream']
        for stage,i in zip(GROUPS,(2,3)):
            e=stream['window'][i]
            val=e['selected'] if e['selected']<9 else -1
            require(val==case[stage]['forecast'])
    return dict(total_eligible_records=len(answers),eligible_by_stage=group(answers),
                all_physical_steps=sum(p['stream']['ticks'] for p in answers),
                role_commits=sum(p['stream']['commits'] for p in answers),
                all_signal_answers=sum(len(p['stream']['readouts']) for p in answers),
                all_role_answers=sum(len(p['stream']['role']) for p in answers))


def collect(home,inputs,write=False):
    absolute=H.lock()
    source_seal=json.loads((inputs/'PREDICTIONS.json').read_bytes())
    require(source_seal['lock']==absolute and source_seal['external_actions']==0)
    expected={f'{source}_{suffix}.json' for source in S.SOURCES for suffix in ['bulk',0,1,2]}
    require(set(source_seal['files'])==expected)
    for name,value in source_seal['files'].items():
        require(S.h((inputs/name).read_bytes())==value)
    plans={}
    # Recover and check the independent feature-only log for all six streams.
    for number,source in enumerate(S.SOURCES):
        rows=S.features(source,home)
        indexes,unique=S.streams(source,rows)
        host=[S.observe(source,r) for r in rows]
        bulk=json.loads((inputs/f'{source}_bulk.json').read_bytes())
        require(bulk['sensor']==number and bulk['lock']==absolute)
        require(bulk['sha']==S.h(b''.join(S.token(z) for z in host)))
        verify=[R.verify_source(home,inputs,source,j) for j in range(3)]
        frames,_,_=S.split(source,rows,host)
        for j,artifact in enumerate(verify):
            data=artifact['stream']
            require(data['raw_codes']==S.h(frames[j]) and data['source']==number and data['slot']==j)
            require(data['lock']==absolute)
        plans[source]=(rows,indexes,unique,host,bulk,verify)
    require(len({p['stream']['binding'] for *_,cases in plans.values() for p in cases})==6)
    require(len({p['stream']['model'] for *_,cases in plans.values() for p in cases})==6)
    seal=H.save('PREDICTIONS',source_seal,write)
    actual=[]
    diagnostic={}
    for source in S.SOURCES:
        rows,indexes,unique,host,bulk,cases=plans[source]
        truth=labels(source,home)
        risk=[]
        for i,t in enumerate(truth):
            response={name:decisions(j,host[i],bulk['outputs'][i]) for name,j in zip(GROUPS,(6,7))}
            risk.append(dict(truth=t,**response))
        used={rows[i] for ids in indexes for i in ids}
        outside=[d for i,d in enumerate(risk) if rows[i] not in used]
        unique_only={rows[i]:d for i,d in enumerate(risk) if rows[i] not in used}
        formal=[]
        for case in cases:
            i=case['row']
            item=dict(case,source=source,**risk[i])
            item['codes']=[list(row) for row in item['codes']]
            for stage,j in zip(GROUPS,(2,3)):
                vote=case['stream']['window'][j]['selected']
                require(item[stage]['forecast']==(vote if vote<9 else -1))
            formal.append(item)
        actual.extend(formal)
        diagnostic[source]=dict(
            rows=len(rows),unique=unique,overlap_by_identity=len(rows)-len(outside),distinct_formal_inputs=len(used),
            all_rows=group(risk),outside_formal=group(outside),unique_outside_rows=len(unique_only),
            formal=group(formal),per_label=[evaluate([(r['truth'],r['complete']) for r in risk if r['truth']==k])['forecast'] for k in range(10)])
    packet=envelope(external_actions=0,cases=actual,lock=absolute,predictions=seal)
    w=H.save('WINDOW',packet,write)
    result=published(packet)
    summary=summary_doc(diagnostic,w,seal,result)
    H.save('RESULTS',summary,write)
    return summary


def summary_doc(diagnostic,window,seal,result):
    return envelope(external_actions=0,window=window,predictions=seal,readouts=result,
                    sources=diagnostic,review={p:S.h((ROOT/p).read_bytes()) for p in
                        ('score.py','reference.py','replay.py','check.py')})


if __name__=='__main__':
    raise SystemExit('Use replay.py for complete verification')
