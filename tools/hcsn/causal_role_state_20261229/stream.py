"""Use raw visible history and independently generated target arrays. No corpus redistributed."""
import json,tempfile
from bridge import *
from corpus import streams,model
from stem import step


def reject(f):
    try:f()
    except (ValueError,AssertionError):return True
    raise AssertionError('expected rejection')


def test(dev,cache,temp):
    weights,_=model()
    logs=np.linspace(-71.,0.,65537)
    q=encode(logs)
    for invalid in (-71.01,np.nan,np.inf,0.001):reject(lambda:encode(np.array([invalid])))
    groups=json.loads((HERE/'RESULTS.json').read_bytes())['groups']
    with tempfile.TemporaryDirectory() as t:
        op=Native(t)
        op(q,np.full(len(logs),B0),np.full(len(logs),A0),0,0)
        mx=0.
        gap=0.
        count=0
        files=[]
        for i,(g,h,blocks) in enumerate(streams(dev,cache)):
            if i not in (0,5,18,19,50):continue
            machine=Circuit(weights,op)
            reject(machine.distribution)
            reject(lambda:machine.reveal(0))
            losses=[]
            with np.load(temp/f'{i:02}.npz',allow_pickle=False) as z:
                labels=z['roles']
                p=z['p'][:,:,0]
                need(h==str(z['blob']),'identity')
            a=np.full(DIMS,A0,dtype=np.int64)
            b=np.full(DIMS,B0,dtype=np.int64)
            for j,block in enumerate(blocks):
                machine.start(block[:64],block[64])
                reject(lambda:machine.start(block[:64],block[64]))
                words=encode(np.log(p[j]))
                for k,y in enumerate(block[65:]):
                    pred=machine.distribution()
                    r,experts,out=machine.pending
                    need(labels[j,k]==r and np.array_equal(p[j,k],experts[:,y]),'causal')
                    mx=max(mx,abs(float(pred.sum())-1))
                    pred.fill(0.)
                    if not k:
                        reject(machine.distribution)
                        reject(lambda:machine.reveal(256))
                    score=machine.reveal(y)
                    need(score==-math.log(out[y]),'alias')
                    b[r],a[r]=step(tuple(c[k] for c in words),b[r],a[r])
                    need(np.array_equal(machine.b,b) and np.array_equal(machine.a,a),'all rows')
                    count+=1
                    if j>=len(blocks)//2:losses.append(score)
            reject(machine.distribution)
            reject(lambda:machine.reveal(1))
            reference=next(f for f in groups[g]['files'] if f['blob']==h)
            gap=max(gap,abs(float(np.mean(losses))-reference['whole'][0]))
            files.append(dict(blob=h,positions=machine.tick))
        need(gap<1e-12 and count==21120,'batch')
        return dict(files=files,peak_normalization=mx,peak_file_gap=gap,steps=count,
                    boundary_grid=len(logs),hia=op.report)


if __name__=='__main__':
    print(json.dumps(test(*map(Path,sys.argv[1:])),sort_keys=True,indent=2))
