"""Reconstruct a single in-window observation and its exact integer tensors, without its label."""
import argparse,json
from pathlib import Path
import reader
from calendar_form.contract import envelope,require,canonical
import sensor as S


def tensors(home,source,stream,n):
    require(source in S.SOURCES and 0<=stream<3 and n in (2048,2049))
    slot=stream+(3 if source==S.OPT else 0)
    case=json.loads((S.ROOT/'WINDOW.json').read_bytes())['cases'][slot]
    require(case['source']==source and case['stream']['slot']==stream)
    phase=n-2041
    event=case['stream']['window'][n-2046]
    rows=S.features(source,home)
    row=rows[case['row']]
    require(S.h(row)==case['row_sha256'] and S.streams(source,rows)[0][stream][256]==case['row'])
    seen=[None]*len(row)
    for indices in S.order(source)[:phase]:
        for i in indices:
            seen[i]=row[i]
    # Future fields replaced with zeros in the host rerun. The carried prefixes cannot depend on them.
    visible=bytes(v or 0 for v in seen)
    detail=S.observe(source,visible,True)
    for i in range(phase):
        require(detail[i][0]==case['host_scores'][i] and list(detail[i][1])==case['codes'][i])
    def expanded(k):
        result=[]
        for code in case['codes'][k-2:k]:
            result.extend([v/1000 for v in code]+[-1. if j%2==0 else 1.] for j in range(12))
        return result+[[0.]*5]
    return envelope(external_actions=0,source=source,stream=stream,step=n,line=case['row']+1,
                    visible=seen,positions=S.order(source)[:phase],
                    host_scores=case['host_scores'][:phase],codes=case['codes'][:phase],
                    prediction_inputs=expanded(phase-1),current_inputs=expanded(phase),event=event)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    p.add_argument('--source',choices=S.SOURCES,required=True)
    p.add_argument('--stream',type=int,choices=(0,1,2),required=True)
    p.add_argument('--step',type=int,choices=(2048,2049),required=True)
    a=p.parse_args()
    print(canonical(tensors(a.data,a.source,a.stream,a.step)).decode('ascii'))
