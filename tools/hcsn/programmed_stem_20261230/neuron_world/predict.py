"""Only dev_batch and dev_questions enter this process as data, never the reference-answer file."""
from registry import *
from build_world import emit,run

NAMES=['merged','compatible','complete','empty','restored','mixed','atoms','filter','chain']
def stage_sig(batch):
    keys=('generation','window','tuple','steps','calibration','drives','formal','votes_error','activations',
           'generic_denials','gate_negative','guard_cases','resource_overruns','authority')
    return sig({k:batch[k] for k in keys})

def predict(src,deps,tmp):
    locked()
    questions,groups,d,p,u=extract(src)
    stream,idx,physical=plans(questions,d,deps,tmp)
    sets=views(d,u,groups)
    # Repeated, non-NL, stable keys of singleton transactions. Keep them out of all natural denominators.
    controls=[C.query(key[0]&4095,key[0]>>12) for key in sets[0] if len(key)==1][:12]
    need(len(controls)==12)
    physical+= [q for q in controls for _ in range(2)]
    ordered=sorted(set(stream['field'])|set(physical))
    planned={'source':sig(freeze()),'requests':sig(groups),'questions':sig(questions),
        'programs':sig(stream),'sample':sig(idx),'numeric':sig(ordered),'formal':sig(physical)}
    put(tmp/'input.json',planned)
    print('frozen',sig(planned),len(ordered),flush=True)
    exe,meta=emit(tmp,p,u,sets)
    raw,receipt=run(tmp,exe,ordered,physical)
    seal={'planned':planned,'input':receipt['input'],'registry_denials':receipt['registry_denials'],
          'undo_denials':receipt['undo_denials'],'numeric':sig(raw),
          'votes':[[stage_sig(q) for q in s['formal']] for s in receipt['stages']]}
    put(tmp/'native.json',seal)
    # No alternative routing after native execution.
    from checks import verify
    evidence=verify(ordered,physical,raw,receipt,meta,d,p,u,groups,deps,tmp)
    codes=stream['field']
    out={}
    for name,rows,s in zip(NAMES,raw,receipt['stages'],strict=True):
        prog=dict(zip(ordered,rows,strict=True))
        values=[prog[q][:2] for q in codes]
        actual=[r[:2] for batch in s['formal'][:3] for r in batch['formal']]
        need(actual==[values[i] for i in idx])
        out[name]=values
    mask=[int(x==y and x!=NULL) for x,y in zip(codes,stream['flat'],strict=True)]
    out['complete_agree']=[v if agree else [6,0] for v,agree in zip(out['complete'],mask,strict=True)]
    # The only evaluation hand-off is a fixed answer alphabet, positions and an integrity seal.
    predictions={'outputs':out,'positions':idx,'labels':d.labels,'questions':sig(questions)}
    seal['score_input']=put(tmp/'for_score.json',predictions)
    locked()
    put(tmp/'receipts.json',dict(seal=seal,meta=meta,check=evidence,authority='DENY_ALL',actions=0))
    print('sealed',sig(seal),flush=True)
if __name__=='__main__':
    need(len(sys.argv) in (4,5))
    a=[Path(v).resolve() for v in sys.argv[1:]]
    need(a[2].parent==HERE)
    if not (a[2]/'compiled').is_dir():prepare(a[2],a[3] if len(a)==4 else None)
    predict(*a[:3])
