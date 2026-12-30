"""Reproduce raw 160/16, extract independent bounded candidate views.
The evidence file is a scratch cache for score computation, not a published artifact."""
from pathlib import Path
import hashlib,sys,json,os,time,tempfile
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

PINS={
  'film_enroll.py':'e0571ba0cdf2931935b578453a1230c50d688a5fa917b2931907f0dfa95549eb',
  'film_gallery.py':'91d079df258fbe6dd476a324ad058dea80f808b2367bb13ba20cd40cc8ec041a',
  'film_seek.py':'a18ca3f740b303ab9cef8c11e7d642833bd8943e73eb567e88927760ca8dd2a8',
  'film_seek.c':'c96e85a95e1a374aa8e9480d6c13325341e26a4dcb38867a3bde76e0f40733d1',
  'train.npz':'56065071a22c6a51359dd03a8c3930b590348b4cd611a56babc312be6fc45a42',
  'train598.npz':'8c33f82dce5a018bdc6da6cb9ba698f655afed4fde397cc20014a45199aacf59',
  'train_questions.jsonl':'9cae24a2cf10b6cc25524013aeb1ab96443a8e21d3257360dbda7607385845c7',
  'kb_entity_dict.txt':'9c15b4b7d5b0bf4fe035361fa8a8737722c0019ad8296c9c7e57f540c8741661'}
def require(ok,key):
    if not ok:raise ValueError(key)


def pin(p):
    require(hashlib.sha256(p.read_bytes()).hexdigest()==PINS[p.name],p.name)
    return p


def topics(training,voice):
    names=pin(voice/'kb_entity_dict.txt').read_text().splitlines()
    ids={}
    for i,row in enumerate(names):
        j,s=row.split('\t')
        require(i==int(j),'dictionary')
        ids[s]=i
    subjects=[];forms=[]
    for row in pin(training/'train_questions.jsonl').read_text().splitlines():
        q=json.loads(row)
        l=q.index('[');r=q.rindex(']')
        subjects.append(ids[q[l+1:r]])
        forms.append(q[:l]+'[]'+q[r+1:])
    require(len(forms)==598 and len(set(forms))==521,'projection')
    return np.asarray(subjects),forms


def gather(home,training,voice,dest,workers=3):
    require(1<=workers<=4,'workers')
    for k in ('film_enroll.py','film_gallery.py','film_seek.py','film_seek.c'):
        pin(home/k)
    pin(training/'train.npz')
    sys.path.insert(0,str(home.resolve()))
    import film_enroll as en
    from film_seek import frames,response
    tempfile.tempdir=str(dest.parent.resolve())
    kernel=en.Search(workers)
    tic=time.monotonic()
    questions=[en.prepare(x) for x in en.raw(training)]
    names,clips=en.gallery((voice/'kb_entity.npz',voice/'kb_entity_dict.txt'))
    gallery=[en.prepare(x) for x in clips]
    del clips,names
    n=np.array(list(map(len,gallery)),dtype='f4')
    qlength=np.array(list(map(len,questions)),dtype='i4')
    coarse,left,right=kernel.score(frames(questions,4),frames(gallery,4),.14)
    # Existing first pass supplies the first 160; extra scores are a separate budget arm.
    official=coarse+np.float32(.56)/np.sqrt(n)
    base=np.array([np.argsort(r,kind='stable')[:480].copy() for r in official])
    alt=np.array([np.argsort(r,kind='stable')[:640].copy() for r in coarse])
    extra=np.asarray([q[~np.isin(q,o)][:160] for o,q in zip(base,alt)])
    ids=np.column_stack((base,extra)).astype('i4')
    data=dict(ids=ids,coarse=np.take_along_axis(coarse,ids,axis=1),
        ca=np.take_along_axis(left,ids,axis=1)*4,cb=np.take_along_axis(right,ids,axis=1)*4,
        lengths=n[ids],gallery_lengths=n,question_length=qlength)
    del coarse,left,right,official,base,alt
    print('coarse',round(time.monotonic()-tic,3),flush=True)
    def measure(name,xs,bank,stride,gap):
        d,a,b=kernel.score(frames(xs,stride),frames(bank,stride),gap,ids)
        data[name]=d;data[name+'a']=a*stride;data[name+'b']=b*stride
        print(name,round(time.monotonic()-tic,3),flush=True)
    measure('raw',questions,gallery,1,.16)
    cost=data['raw'][:,:160]+np.float32(2.)/np.sqrt(n[ids[:,:160]])
    choice=np.argsort(cost,axis=1,kind='stable')[:,:16]
    with np.load(pin(home/'train598.npz'),allow_pickle=False) as z:
        for old,new in [('ids','ids'),('lengths','lengths'),('score','raw'),('start','rawa'),('end','rawb')]:
            require(np.array_equal(z[old],np.take_along_axis(data[new],choice,axis=1)),old)
    np.savez(dest,**data)
    print('raw snapshot',flush=True)
    measure('renew',response(questions),response(gallery),1,.16)
    # Independent velocity cues. Sum clipped differences over two strides.
    def velocity(x):
        a=np.pad(x,((2,2),(0,0)),mode='edge')
        return x+np.float32(.55)*(a[3:-1]-a[1:-3])+np.float32(.25)*(a[4:]-a[:-4])
    measure('delta',[velocity(x) for x in questions],[velocity(x) for x in gallery],1,.16)
    measure('wide',questions,gallery,2,.32)
    measure('flex',questions,gallery,2,.05)
    np.savez(dest,**data)
    print('all snapshot',flush=True)


if __name__=='__main__':
    gather(*map(Path,sys.argv[1:]))
