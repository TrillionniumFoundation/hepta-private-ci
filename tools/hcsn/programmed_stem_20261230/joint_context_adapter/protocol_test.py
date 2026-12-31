"""Synthetic stream protocol tests. No held-out text is accessed."""
from pathlib import Path
import sys,tempfile,struct,hashlib,math
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
import session,build
def exercise(stage,np):
    data=bytes(range(256))*3+b'\0A = XX A = XX\n\xff'
    ref,_=build.r.invoke(stage,data,'control')
    blocks={}
    costs={}
    for mode in ('both','share10','fusion'):
        rows=[]
        with session.Session(stage,mode)as reader:
            for value in [None,*data]:
                if value is not None:reader.observe(value)
                for law in reader.probabilities.values():
                    assert min(law)>0 and abs(math.fsum(law)-1)<1.e-10
                rows.append(reader.frame)
            for invalid in (-1,256,None,True,b'a'):
                try:reader.observe(invalid)
                except ValueError:pass
                else:raise AssertionError('invalid byte accepted')
            assert reader.seen==len(data)
        assert [row['seen'] for row in reader.cost()]==[0,len(data)]
        costs[mode]=reader.cost()
        blocks[mode]=rows
    assert all(x==a+b for x,a,b in zip(blocks['both'],blocks['share10'],blocks['fusion'],strict=True))
    p=np.frombuffer(b''.join(blocks['both']),'<f8').reshape(len(data)+1,2,256)
    y=np.frombuffer(data,'u1')
    for k,j in enumerate([0,73]):
        assert np.array_equal(p[:-1,k].argmax(axis=1),ref[:,j+2])
        nll=-np.log(p[np.arange(len(data)),k,y])
        assert abs(nll-ref[:,j]).max()<1.e-11
    with session.Session(stage)as reader:
        assert reader.frame==blocks['both'][0]
    assert len(reader.cost())==1
    return dict(bytes=len(data),frames=len(data)+1,sha256=hashlib.sha256(b''.join(blocks['both'])).hexdigest())
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable checks')
    root=Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir=root/D.name)as tmp:
        stage=Path(tmp)
        np=build.compile_adapter(root,stage)
        print(exercise(stage,np))
