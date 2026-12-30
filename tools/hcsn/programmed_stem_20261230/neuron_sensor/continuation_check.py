"""Check the extra (post hoc) numerical witnesses and their source rows."""
import argparse,json
from pathlib import Path
import continuation as C
import reader as H
import sensor as S
import independent as I
import reference as R
import score as V
from calendar_form.contract import require,canonical,envelope


def event_record(stream,source,rows,block):
    ids,seq,raw=block
    require(S.h(raw)==stream['raw_codes'] and len(seq)==2050)
    R.check_window(stream)
    # Reconstruct all 2,050 source symbols and submission decisions.
    pieces=[[seq[0]]]+[seq[i:i+8] for i in range(1,2049,8)]+[[seq[-1]]]
    ledger=[]
    for part in pieces:
        for symbol,error in I.reconstruct(part):
            n=len(ledger)+1
            vote=9
            if n in (2048,2049) and error<=268 and symbol<9:
                vote=symbol
            ledger.append([symbol,error,vote])
    require(len(ledger)==2050 and S.h(canonical(ledger))==stream['evidence'])
    row=ids[256]
    detail=S.observe(source,rows[row],True)
    vec=[list(code) for _,code in detail]
    require(all(event['current']==list(seq[event['n']-1]) for event in stream['window']))
    panel=I.reconstruct(vec)
    stages={stage:V.decisions(i,vec,panel) for stage,i in zip(V.GROUPS,(6,7))}
    for j,stage in enumerate(V.GROUPS):
        selection=stream['window'][j+2]['selected']
        require(stages[stage]['forecast']==(-1 if selection==9 else selection))
    return dict(source=source,row=row,row_sha256=S.h(rows[row]),block_sha256=S.h(canonical(ids)),
        stream_index=stream['slot'],codes=vec,host_scores=[dist for dist,_ in detail],
        roles=stream['role'],readouts=stream['readouts'],**stages)


def verify(home,write=False):
    lock=C.seal()
    main=json.loads((S.ROOT/'WINDOW.json').read_bytes())
    old=[v['stream'] for v in main['cases']]
    blob=(S.ROOT/'CONTINUATION.json').read_bytes()
    follow=json.loads(blob)
    require(follow['lock']==lock and follow['external_actions']==0 and not follow['executed'])
    extra=follow['streams']
    require(len(extra)==len(old)==6)
    for key in ('binding','model'):
        require(len({s[key] for s in old+extra})==12)
    require(len({s['weights'] for s in old+extra})==1)
    summaries=[]
    for number,kind in enumerate(S.SOURCES):
        rows,plans=C.plan(kind,home)
        for j,block in enumerate(plans):
            stream=extra[3*number+j]
            require(stream['source']==number and stream['slot']==j)
            summaries.append(event_record(stream,kind,rows,block))
    labels={kind:V.labels(kind,home) for kind in S.SOURCES}
    for item in summaries:
        item['truth']=labels[item['source']][item['row']]
    totals=dict(physical=sum(s['ticks'] for s in extra),commits=sum(s['commits'] for s in extra),
        signals=sum(len(s['readouts']) for s in extra),answers=sum(len(s['role']) for s in extra))
    doc=envelope(lock=lock,predictions=S.h(blob),external_actions=0,cases=summaries,statistics=V.group(summaries),
                 totals=totals,check=S.h(Path(__file__).read_bytes()))
    H.save('CONTINUATION_RESULT',doc,write)
    for v in summaries:
        print(v['source'],v['row']+1,v['truth'],v['readouts'],v['roles'])
    print(totals,doc['statistics'])
    return doc


def tensor(home,index,n):
    require(0<=index<6 and n in (2048,2049))
    doc=json.loads((S.ROOT/'CONTINUATION_RESULT.json').read_bytes())
    raw=(S.ROOT/'CONTINUATION.json').read_bytes()
    require(doc['predictions']==S.h(raw))
    event=json.loads(raw)['streams'][index]['window'][n-2046]
    v=doc['cases'][index]
    src=v['source']
    row=S.features(src,home)[v['row']]
    phase=n-2041
    visible=[None]*len(row)
    for group in S.order(src)[:phase]:
        for j in group:
            visible[j]=row[j]
    details=S.observe(src,bytes(x or 0 for x in visible),True)[:phase]
    codes=[list(c) for _,c in details]
    scores=[s for s,_ in details]
    require(v['codes'][:phase]==codes and v['host_scores'][:phase]==scores)
    require(event['current']==codes[-1] and event['previous']==codes[-2])
    def frames(pair):
        return [[x/1000 for x in code]+[1. if j%2 else -1.] for code in pair for j in range(12)]+[[0.]*5]
    return envelope(external_actions=0,source=src,line=v['row']+1,visible=visible,step=n,
        codes=codes,host_scores=scores,prediction_inputs=frames(codes[-3:-1]),current_inputs=frames(codes[-2:]),event=event)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',type=Path,required=True)
    p.add_argument('--tensor',type=int,choices=range(6))
    p.add_argument('--step',type=int,choices=(2048,2049),default=2049)
    opt=p.parse_args()
    if opt.tensor is None:
        verify(opt.data)
    else:
        print(canonical(tensor(opt.data,opt.tensor,opt.step)).decode('ascii'))
