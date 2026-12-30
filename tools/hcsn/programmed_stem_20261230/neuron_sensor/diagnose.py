"""Partition the two refusal mechanisms after scoring. No runtime is used here."""
from pathlib import Path
import argparse,json
import reader as H
import sensor as S
import independent as I
import score as V
from calendar_form.contract import require,canonical,envelope


def diagnose(home,write=False):
    lock=H.lock()
    cache=json.loads((S.ROOT/'PREDICTIONS.json').read_bytes())
    summary=json.loads((S.ROOT/'RESULTS.json').read_bytes())
    result={}
    for number,source in enumerate(S.SOURCES):
        rows=S.features(source,home)
        blocks,unique=S.streams(source,rows)
        codes=[S.observe(source,r) for r in rows]
        scores=[I.reconstruct(stream) for stream in codes]
        batch=dict(source=source,sensor=number,sha=S.h(b''.join(S.token(z) for z in codes)),outputs=scores,
            unique=unique,order=S.h(canonical(blocks)),lock=lock)
        require(cache['files'][source+'_bulk.json']==S.h(canonical(batch)+b'\n'))
        truth=V.labels(source,home)
        groups={kind:[0,0] for kind in ('drift','reserved_nine','admitted')}
        for i,t in enumerate(truth):
            previous=scores[i][-2][0]
            latest,gap=scores[i][-1]
            require((latest==previous)==(gap<=268))
            key='drift' if previous!=latest else ('reserved_nine' if latest==9 else 'admitted')
            groups[key][int(t!=latest)]+=1
        measured=summary['sources'][source]['all_rows']['complete']['forecast']
        ok,wrong=groups['admitted']
        require(ok==measured['correct'] and wrong==measured['error'])
        require(sum(groups['drift']+groups['reserved_nine'])==measured['refused'])
        result[source]={k:dict(nearest_correct=v[0],nearest_error=v[1],n=sum(v)) for k,v in groups.items()}
        result[source]['semantic_error_among_answers_ppm_floor']=wrong*1_000_000//(ok+wrong)
    doc=envelope(runtime_ticks=0,external_actions=0,lock=lock,groups=result,
        diagnostic_programs={name:S.h((S.ROOT/name).read_bytes()) for name in ('independent.py','diagnose.py','tensors.py')})
    H.save('DIAGNOSIS',doc,write)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    print(diagnose(p.parse_args().data))
