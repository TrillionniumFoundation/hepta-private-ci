"""No downloader. Supply a pinned split and the offline compiler dependencies."""
from bridge import *
import tempfile
import proof,ledger,front
import compile_route as rust

def operational(v):
    # Omit physical timing and filesystem allocation from the deterministic transcript.
    keys=('generation','steps','role_replays','model','weights','tuple','window','calibration','guard_cases',
          'gate_negative','generic_denials','resource_overruns','neuron_reopens','nonabstained',
          'first_pass_ignored','formal','drives','votes_error','activations','authority')
    return {k:v[k] for k in keys}
def run(corpus,deps,tmp):
    locked()
    lex,t,u=cut(corpus)
    stream,flags,idx,main,front_stats=front.plan(corpus,deps,tmp,lex)
    need(len(idx)==len(main)==72)
    public_codes=sorted(set().union(*[set(v) for v in stream.values()]))
    states,pivot,history=ledger.branch(t,u)
    addresses,control,pos=ledger.stress(t,states[1],pivot)
    need(len(control)==24)
    physical=main+control
    ordered=sorted(set(public_codes)|set(addresses)|set(physical)|{NULL})
    need(1<=len(ordered)<=100000)
    seals={'program':sig(freeze()),'front':sig(front_stats),'modes':sig(stream),
           'formal_input':sig(physical),'ordered':sig(ordered),'history':sig(history)}
    evidence=tmp/'sealed'
    evidence.mkdir(exist_ok=True)
    print('fixed routes',len(ordered),'natural',len(public_codes),'admitted',front_stats['counts'].get('route',0),flush=True)
    identity=pack(seals)
    if not (evidence/'plan').exists():
        (evidence/'plan').write_bytes(identity)
    need((evidence/'plan').read_bytes()==identity)
    arms=[]
    mechanisms=[]
    for epoch,rows in enumerate(states,1):
        locked()
        f=evidence/f'{epoch}.json'
        if not f.exists():
            exe,meta=rust.emit(tmp,rows,epoch)
            data,receipt=rust.run(tmp,exe,ordered,physical)
            scratch=f.with_suffix('.partial')
            scratch.write_bytes(pack([data,receipt,meta]))
            scratch.replace(f)
        data,receipt,meta=read(f)
        need(receipt['age']==epoch)
        direct={'ordered':sig(data),'final':sig([operational(v) for v in receipt['formal']]),
                'binding':sig(meta),'full_input':receipt['input'],'bank':receipt['bank']}
        seals[str(epoch)]=sig(direct)
        print('sealed predictions',epoch,seals[str(epoch)],flush=True)
        arm=(data,receipt,meta)
        mechanisms.append(proof.verify(rows,ordered,physical,arm))
        arms.append(arm)
    for i,j in ((0,4),(1,3)):
        a,b=arms[i],arms[j]
        need(a[0]==b[0] and a[1]['bank']==b[1]['bank'] and a[2]==b[2])
        for aa,bb in zip(a[1]['formal'],b[1]['formal'],strict=True):
            need(aa['tuple']!=bb['tuple'] and aa['votes_error']==bb['votes_error'] and aa['formal']==bb['formal'])
    need(len({arm[1]['bank'] for arm in arms})==4)
    need(len({arm[1]['input'] for arm in arms})==1)
    need(len({arm[1]['formal'][0]['tuple'] for arm in arms})==6)
    diagnostic={'design_positive_inputs':pos}
    for name,qs in [('structural',addresses),('stress',control)]:
        lookup=[dict(zip(ordered,arm[0],strict=True)) for arm in arms]
        left,right=lookup[:2]
        delta=Counter()
        for q in qs:
            a,b=left[q],right[q]
            delta['route']+=a[2:7]!=b[2:7]
            delta['value']+=a[1]!=b[1]
            delta['status']+=a[0]!=b[0]
            delta['collateral_other_subject']+=q[0]!=pivot[0] and a[1]!=b[1]
            delta['collateral_multihop']+=q[1]>1 and a[1]!=b[1]
        diagnostic[name]={'n':len(qs),'delta':dict(delta),
                         'counts':[dict(Counter(C.OUTCOMES[z[q][0]] for q in qs)) for z in lookup]}
    diagnostic['changed_shards']=[[i for i,(v,w) in enumerate(zip(arms[0][2]['hashes'],arm[2]['hashes'])) if v!=w]
                                  for arm in arms]
    print('all predictions and role checks sealed',flush=True)
    sys.path[:0]=[str(HERE),str(FP)]
    import score
    need(Path(score.__file__)==HERE/'score.py')
    edits={k for k,v in u.items() if t.get(k)!=v}
    summary=score.report(corpus,lex,stream,flags,idx,ordered,arms,edits,pivot)
    need(summary['parent']==summary['restored'] and summary['single']==summary['undo_batch'])
    locked()
    return dict(locks=seals,front=front_stats,formal_natural=len(idx),unique_natural=len(public_codes),
        overlay=history,mechanism=mechanisms,metrics=summary,sensitivity=diagnostic,authority='DENY_ALL',external_actions=0)
def record(result):
    dest=HERE/'RESULTS.json'
    if dest.exists():
        need(dest.read_bytes()==pack(result)+b'\n')
        print('identical',sha(dest.read_bytes()),flush=True)
    else:
        print('saved',put(dest,result),flush=True)
if __name__=='__main__':
    need(len(sys.argv) in (3,4))
    args=[Path(s).resolve() for s in sys.argv[1:]]
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        tmp=Path(td)
        rust.prepare(tmp,args[2] if len(args)==3 else None)
        record(run(args[0],args[1],tmp))
