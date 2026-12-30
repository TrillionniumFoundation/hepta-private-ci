"""No downloader. Supply a pinned split and the offline compiler dependencies."""
from bridge import *
import tempfile
import front,proof
import compile_route as rust

def operational(v):
    # Omit physical timing and filesystem allocation from the deterministic transcript.
    keys=('generation','steps','role_replays','model','weights','tuple','window','calibration','guard_cases',
          'gate_negative','generic_denials','resource_overruns','neuron_reopens','nonabstained',
          'first_pass_ignored','formal','drives','votes_error','activations','authority')
    return {k:v[k] for k in keys}
def run(corpus,deps,folder,source=None,resume=False):
    locked()
    tmp=folder/'offline' if resume else rust.initialize(folder,source)
    stream,flags,idx,physical,front_stats=front.plan(corpus,deps,folder)
    ordered=sorted(set().union(*[set(v) for v in stream.values()]))
    roots=proof.table()
    need(len(idx)>=24 and 1<=len(ordered)<=100000)
    seals={'program':sig(freeze()),'front':sig(front_stats),'modes':sig(stream),
           'opaque_sample':sig(physical),'ordered':sig(ordered)}
    evidence=folder/'seals'
    evidence.mkdir()
    print('fixed routes',len(ordered),'formal',len(idx),'admitted',front_stats['counts'].get('route',0),flush=True)
    put(evidence/'input',seals)
    def forward(t,generation):
        locked()
        exe,meta=rust.emit(tmp,t,generation)
        data,receipt=rust.run(tmp,exe,ordered,physical)
        need(receipt['age']==generation)
        direct={'ordered':sig(data),'final':sig([operational(v) for v in receipt['formal']]),
                'binding':sig(meta),'full_input':receipt['input'],'bank':receipt['bank']}
        seals[str(generation)]=put(evidence/str(generation),direct)
        print('sealed predictions',generation,seals[str(generation)],flush=True)
        return data,receipt,meta
    parent=forward(roots,1)
    need(sha((evidence/'1').read_bytes())==seals['1'])
    child,changed,edit_stats=proof.overlay(corpus,roots)
    undo={addr:roots.get(addr) for addr in changed}
    prior_hash=sha(C.snapshot(roots))
    edited=forward(child,2)
    restored=child.copy()
    for addr,v in undo.items():
        if v is None:del restored[addr]
        else:restored[addr]=v
    need(restored==roots and prior_hash==C.NUM)
    rollback=forward(restored,3)
    need(parent[0]==rollback[0] and parent[1]['bank']==rollback[1]['bank']!=edited[1]['bank'])
    for aa,bb in zip(parent[1]['formal'],rollback[1]['formal'],strict=True):
        need(aa['tuple']!=bb['tuple'] and aa['votes_error']==bb['votes_error'] and aa['formal']==bb['formal'])
    arms=[parent,edited,rollback]
    mechanism=[proof.inspect(stream,ordered,physical,t,obj) for t,obj in zip((roots,child,restored),arms)]
    need(all(sha((evidence/str(g)).read_bytes())==seals[str(g)] for g in (1,2,3)))
    print('all predictions and role checks sealed',flush=True)
    sys.path[:0]=[str(HERE),str(FP)]
    import score
    need(Path(score.__file__)==HERE/'score.py')
    metrics=score.report(corpus,stream,flags,idx,ordered,arms,changed)
    need(metrics['parent']==metrics['restored'])
    locked()
    return dict(locks=seals,front=front_stats,physical_records=len(idx),unique_numeric=len(ordered),
        overlay=edit_stats,mechanism=mechanism,metrics=metrics,authority='DENY_ALL',external_actions=0)
def record(result):
    dest=HERE/'RESULTS.json'
    if dest.exists():
        need(dest.read_bytes()==pack(result)+b'\n')
        print('independent repeat identical',sha(dest.read_bytes()),flush=True)
    else:
        print('saved',put(dest,result),flush=True)
if __name__=='__main__':
    need(len(sys.argv) in (3,4))
    args=[Path(s).resolve() for s in sys.argv[1:]]
    with tempfile.TemporaryDirectory(dir=HERE) as td:
        record(run(args[0],args[1],Path(td),args[2] if len(args)==3 else None))
