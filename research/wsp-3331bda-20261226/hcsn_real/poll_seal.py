"""Qualify GPU endpoints before observing validation. Export digests, not weight arrays."""
from poll_build import *
from second_fit import cost
ANS=['df4775a1aee2a4ac2d72cc30d61b3cbce8ea954ba9e5e5a6ba9e05d3a5fcd483','9708b0dacef24e114e583abecabb3fa8ed72aa94b9e040041fec7e91a68ce083']
SOURCES=['fea5c67cb5eb0072685e60c44083c48a81335d76b8e994be2ec955a9e910ea9a','2448044422cff6e8e35c466f2bfefc73b245a82d32ec3583a3a4db460fe8c36d']
def main(root,folders):
    assert __debug__ and len(folders)==2
    y,feat=read('fit')
    root.mkdir(mode=0o700)
    cert=json.loads(data(Path('second/bounds.json'),'b27ffd66473e1862a7fa6ec5a391508cf4e6944ecbeb06917b3748ba0437c9b1'))
    record=dict(protocol=sha(Path('POLL_PROTOCOL.zh.md').read_bytes()),code=sha(Path(__file__).read_bytes()),
        worker=sha(Path('poll_job.py').read_bytes()),builder=sha(Path('poll_build.py').read_bytes()),active=False,
        results=ANS,jobs=SOURCES,panels=[],children={})
    for i,folder in enumerate(folders):
        path=Path(folder)
        data(path/'job.py',SOURCES[i])
        q=json.loads(data(path/'results-only.json',ANS[i]))
        assert q['input']==sha(payload(i)) and q['device']=='cuda' and q['gpu']=='Tesla T4' and q['n']==5999
        x,mu,sd=norm(feat[i][:,:8])
        x32=x.astype('<f4').astype('<f8')
        assert np.array_equal(x32[:,:8],np.frombuffer(payload(i),'<f4',count=5999*8).reshape(5999,8))
        old=parent(i)
        assert set(q['arms'])=={a+'_'+b for a in ['zero','parent'] for b in ['white','identity','adam']}
        for arm,z in q['arms'].items():
            assert [r['step'] for r in z['records']]==([64,512,4096] if arm.endswith('adam') else [1,8,32])
            for r in z['records']:
                name=f"{i}_{arm}_{r['step']}"
                U=np.array(r.pop('weights'),dtype='<f8')
                assert U.shape==(9,10) and sha(U.tobytes())==r['sha']
                err=abs(cost(x32,y,U)-r['objective'])
                assert err<1.e-10
                b=install(old,U,mu,sd)
                W=np.frombuffer(b,'<f8',offset=806).reshape(9,10)
                scores=feat[i][:,:8]@W[:8]+W[-1]
                assert abs(x@U-scores).max()<1.e-10
                with (root/(name+'.hcsnq')).open('xb') as f:f.write(b)
                obj=cost(x,y,U)
                record['children'][name]=dict(digest=sha(b),changed=int((W!=np.frombuffer(old,'<f8',offset=806).reshape(9,10)).sum()),
                    objective64=obj,approx_gap=obj-float(cert['runs'][str(i)]['dual_lower']),cost_error32=err,
                    hits=int(sum(scores.argmax(1)==y)),fold_max=float(abs(x@U-scores).max()))
                assert parent(i)==old and b[:806]==old[:806]
        record['panels'].append(q)
    assert len(record['children'])==36 and 'weights' not in json.dumps(record)
    print(dump(root/'train.json',record))
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2:])
