"""Post hoc full execution of every lexically admitted request, retaining duplicate strings."""
from replay import *
def audit(corpus,deps,folder,source=None,reuse=False):
    locked()
    results=read(HERE/'RESULTS.json')
    need(sig(freeze())==results['locks']['program'])
    need(all(results['locks'][k]==v for k,v in read(HERE/'FIRST.json')['sealed'].items()))
    tmp=folder/'offline' if reuse else rust.initialize(folder,source)
    stream,flags,_,_,meta=front.plan(corpus,deps,folder)
    need(sig(meta)==results['locks']['front'] and sig(stream)==results['locks']['modes'])
    all_q=read(corpus/'questions.json')
    ix=sorted((i for i,q in enumerate(stream['field']) if q!=front.NULL),
              key=lambda i:sha(b'NRP1-all-admitted\0'+all_q[i].encode()))
    physical=[stream['field'][i] for i in ix]
    need(len(ix)==results['front']['counts']['route']==251)
    physical.extend([front.NULL]*(-len(ix)%24))
    ordered=sorted(set().union(*[set(v) for v in stream.values()]))
    need(sig(ordered)==results['locks']['ordered'])
    def forward(t,age):
        exe,meta=rust.emit(tmp,t,age)
        raw,receipt=rust.run(tmp,exe,ordered,physical)
        base=results['mechanism'][age-1]
        need(receipt['bank']==base['bank'] and receipt['numeric']==base['numeric'] and meta['shim']==base['source'])
        mapping=dict(zip(ordered,raw,strict=True))
        checked=proof.inspect(stream,ordered,physical,t,(raw,receipt,meta))
        physical_out=[record for v in receipt['formal'] for record in v['formal']]
        need(all(v[:2]==mapping[q][:2] for v,q in zip(physical_out,physical,strict=True)))
        binding=sig([operational(v) for v in receipt['formal']])
        seal={'bank':receipt['bank'],'physical':binding,'packet':receipt['input'],
              'role_calls':checked['physical_ticks'],'replays':checked['replay_steps'],
              'journal_growth':checked['positive_delta'],'generic_denials':checked['generic_denials'],
              'gate_negatives':sum(v['gate_negative'] for v in receipt['formal']),
              'join_negatives':sum(v['guard_cases'] for v in receipt['formal']),
              'reopened':checked['reopens'],'proof':sig(checked)}
        print('sealed all routed',age,binding,flush=True)
        return [v[:2] for v in physical_out[:len(ix)]],seal
    t=proof.table()
    a,p=forward(t,1)
    child,addresses,_=proof.overlay(corpus,t)
    b,c=forward(child,2)
    undo=child.copy()
    for k in addresses:
        if k in t:undo[k]=t[k]
        else:del undo[k]
    need(undo==t)
    d,r=forward(undo,3)
    need(a==d)
    sys.path[:0]=[str(HERE),str(FP)]
    from score import labels
    _,gold,names=labels(corpus)
    report={}
    for key,rows in [('parent',a),('edited',b),('restored',d)]:
        oracle=results['metrics'][key]['numeric']['field']
        counts=Counter(C.OUTCOMES[s] for s,y in rows)
        score={'states':dict(counts),'n':len(rows)}
        for col,task in enumerate(('old','new')):
            correct=sum(bool(y) and names[y] in gold[i][col] for i,(s,y) in zip(ix,rows,strict=True))
            score[task]={'right':correct,'wrong':counts['ok']-correct,'silent':len(rows)-counts['ok']}
            need(all(score[task][k]==oracle[task][k] for k in ('right','wrong')))
        report[key]=score
    out={'source':sha(Path(__file__).read_bytes()),'base':sig(results),'input':sig(physical),
         'previously_evaluated':True,'eligible':len(ix),'all':len(stream['field']),'padding':len(physical)-len(ix),
         'formal':report,'receipts':[p,c,r],'authority':'DENY_ALL','external_actions':0}
    target=HERE/'ALL.json'
    if target.exists():need(read(target)==out)
    else:put(target,out)
    print('all complete',report,flush=True)
if __name__=='__main__':
    need(len(sys.argv) in (3,4))
    args=[Path(s).resolve() for s in sys.argv[1:]]
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        audit(args[0],args[1],Path(td),args[2] if len(args)==3 else None)
