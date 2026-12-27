"""Build only from the public HCSNQ001 fit archive and the two pinned public exports."""
from fit import *
import base64,lzma
def payload(i):
    y,F=read('fit')
    x,mu,sd=norm(F[i][:,:8])
    w=np.frombuffer(parent(i),'<f8',offset=806).reshape(9,10)
    U=np.vstack([w[:8]*sd[:,None],w[-1]+mu@w[:8]])
    U-=U.mean(1,keepdims=True)
    raw=x[:,:8].astype('<f4').tobytes()+y.astype('u1').tobytes()+U.astype('<f8').tobytes()
    assert len(raw)==5999*33+720
    return raw
def build(i,root):
    raw=payload(i)
    job=Path('poll_job.py').read_text()
    script=job.replace("INPUT=None","INPUT="+repr(sha(raw))).replace(
        "DATA=None","DATA="+repr(base64.b85encode(lzma.compress(raw)).decode('ascii')))
    assert script!=job and len(script)==len(script.encode())
    root.mkdir(mode=0o700)
    with (root/'job.py').open('xb') as f:f.write(script.encode())
    print(i,sha(raw),len(script),sha(script.encode()))
if __name__=='__main__':build(int(sys.argv[1]),Path(sys.argv[2]))
