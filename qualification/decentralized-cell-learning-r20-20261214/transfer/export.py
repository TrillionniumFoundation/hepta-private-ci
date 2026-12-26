"""Turn the compact stored fp32 rows back into a fixed-point guarded cell and HIA."""
from experiment import *
from hull import ALL, REF, positive_check, install
from deploy import build
from lower import compiler, exhaustive
from wire import evaluate as wire_evaluate

def recover(root,path,output,hepta):
    # Reconstruct only from the edited stored rows, scale and original feature coordinates.
    records=json.loads((D/'hull.json').read_bytes())
    expected=json.loads((D.parent/'telecom/evidence/consensus.json').read_bytes())['full']
    reference=(D.parent/'telecom/evidence/merged.hia').read_bytes()
    demo=np.vstack([np.zeros(21,int),np.eye(21,dtype=int)])
    rows={}
    for role in ('parent','candidate'):
        t=Tiny(root,role)
        axes0=axes(t.encode(demo))
        for kind in ('basis','white','random'):
            name=role+'_'+kind
            info=records[name]
            raw=(path/(name+'.safetensors')).read_bytes()
            if sha(raw)!=info['sha256']:raise ValueError('wrong updated model bytes')
            after=Tiny(root,role,raw)
            assert np.array_equal(np.delete(t.embedding,ALL,axis=0),np.delete(after.embedding,ALL,axis=0))
            check=positive_check(np.delete(t.embedding,ALL,axis=0),after.embedding[ALL])
            assert check==info['exact']
            if kind=='basis':
                h=axes0
            elif kind=='white':
                h=np.linalg.qr(axes0.T,mode='reduced')[0].T
            else:
                h=axes(np.random.default_rng(301).normal(size=(22,32)))
            relative=(after.embedding[IDS]-after.embedding[REF]).T
            logits=h@relative/info['alpha']
            assert np.max(np.abs(logits*2-np.rint(logits*2)))<.5
            discrete=np.rint(logits*2).astype(np.int64)
            discrepancy=logits-discrete/2
            worst=float(max(np.max(abs(discrepancy[-1]+np.minimum(0,discrepancy[:-1]).sum(0))),
                np.max(abs(discrepancy[-1]+np.maximum(0,discrepancy[:-1]).sum(0)))))
            assert worst<.5 and discrete.tolist()==expected
            profile,source=build(discrete)
            assert source==reference
            assert profile==json.loads((D.parent/'telecom/evidence/merged.json').read_bytes())
            contract=wire_evaluate('r20-telecom-merged',1,bytes.fromhex(json.loads(
                (D.parent/'telecom/evidence/wire.json').read_bytes())['encoder_digest']),
                [0]*21,profile['weights_q24'],profile['bias_q24'])
            rows[name]=dict(max_abs=worst,residual_margin=.5-worst,
                source_sha256=sha(source),head_sha256=contract['head_digest'],
                input_sha256=sha(raw),integer_differences=0)
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        tdir=Path(td)
        fn,h=compiler(hepta,tdir)(tdir/'merged.so',source)
        result=exhaustive(fn,profile)
        assert result==json.loads((D.parent/'telecom/evidence/deployed.json').read_bytes())['check']
    output.write_text(json.dumps(dict(recovered=rows,common_HIA=h,common_check=result),
                    indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('path',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('hepta')
    a=p.parse_args()
    recover(a.root,a.path,a.out,a.hepta)
