"""Post hoc replay on the old, previously scored adverse messages. Not a fresh split."""
import tempfile,json,sys
from pathlib import Path
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import judge,harness as h

def replay(work):
    source=h.seal()
    record=json.loads((h.OLD/'CROSS.json').read_bytes())
    previous=json.loads((h.OLD/'RESULTS.json').read_bytes())
    out={}
    with tempfile.TemporaryDirectory(dir=work/'context_return') as t:
        d=Path(t)
        h.build(work,d)
        np=judge.np=h.inputs.np
        bodies,known=h.inputs.bodies(work)
        for k,parts in zip('AB',h.inputs.reg['streams'],strict=True):
            seq,_=h.inputs.assemble(parts,bodies,known)
            assert h.sha(seq)==previous['streams'][k]['stream_sha']
            baseline=h.run.invoke(d,seq,'control')
            assert h.sha(baseline[:,:336].tobytes())==previous['streams'][k]['forecast_record']
            raw=h.execute(d,seq,'control')
            scores=raw[:,:30].reshape(-1,10,3).copy()
            scores[:,:,2]=(scores[:,:,2]==np.frombuffer(seq,'u1')[:,None])
            assert np.array_equal(scores[:,:4],h.run.decode(baseline)[:,[7,8,9,17]])
            plan=dict(pieces=[dict(p,title=p['id']) for p in parts])
            tags,groups=judge.groups(raw,seq,plan,(d/'base').read_bytes(),scores)
            comparison=record['depth_'+k]['new_transition']
            details={arm:h.run.metrics(scores[tags==4,j]) for j,arm in enumerate(judge.NAMES)}
            for k0,v in comparison.items():assert v==details[k0]
            out[k]=dict(n=len(seq),new_successor=details,effects=judge.effects(raw,scores,tags),
                group=groups['category'],forecast=h.sha(raw[:,:43].tobytes()))
    return dict(source=source,streams=out)
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(replay(Path(sys.argv[1]).resolve()),sort_keys=True,indent=1))
