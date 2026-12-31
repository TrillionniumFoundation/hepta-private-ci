"""One in-memory F32 edit to a previously empty typed address. No source mutation."""
from pathlib import Path
import os,sys,hashlib,re,json
for option in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[option]='1'
import numpy as np
D=Path(__file__).resolve().parent
C=D.parent/'confluence'
sys.path.insert(0,str(C))
from assemble import planes,S
from forward import stream
from reader import Readout,h

BASE='ddf21b373863cae1dde0688dd273f052e8d5e1f7373b415020ce466589af0484'
MANIFEST='f5d46c1d181efa7c743912fde02f412ece0d9ccb359dbd2ee3a917fecc82cc12'
KEY='blocks.20.out.weight'
ADDRESS=(20,3,5)
INDEX=3*128+5
OUT=34
COLS=np.arange(8)*128+5
def need(ok):
    if not ok:raise ValueError('inconsistent model or response')

def load(folder):
    root=folder/'child'
    data=(root/'manifest.json').read_bytes()
    need(h(data)==MANIFEST)
    m=json.loads(data)
    need(m['metadata']['target']==BASE)
    table={}
    for item in m['tensors']:
        chunk,=item['chunks']
        fname=chunk['file']
        need(re.fullmatch('chunk_[0-9]{8}[.]npy',fname))
        file=root/fname
        need(h(file.read_bytes()) == chunk['sha256'])
        z=np.load(file,allow_pickle=False,mmap_mode='r')
        need(z.dtype==np.dtype('<f4') and z.size==item['numel'])
        need(h(z.tobytes())==item['payload_sha256'] and np.isfinite(z).all())
        table[item['name']]=z.reshape(item['shape'])
    need(len(table)==208 and sum(a.size for a in table.values())==100824092)
    return table

def compile_patch(table,parent):
    before=table[KEY]
    goal=parent.array.copy()
    need(not goal[20,384:].any() and parent.decisions[5,5]==1)
    need(planes(goal[20]).tobytes()==before[S].tobytes())
    goal[20,INDEX,2]=1
    target=planes(goal[20])
    trial=before.copy()
    trial[S]=target
    rows,cols=np.where(before.view('<u4')!=trial.view('<u4'))
    need(np.all(rows==OUT) and np.array_equal(cols,COLS))
    return dict(base=BASE,manifest=MANIFEST,target=h(goal.tobytes()),tensor=KEY,row=OUT,
                columns=COLS.tolist(),address=list(ADDRESS),
                before=h(before.tobytes()),after=h(trial.tobytes()),
                from_f32_hex=before[OUT,COLS].tobytes().hex(),
                to_f32_hex=trial[OUT,COLS].tobytes().hex())

def apply_patch(table,patch,undo=False):
    need(patch['base']==BASE and patch['manifest']==MANIFEST and patch['tensor']==KEY)
    need(patch['columns']==COLS.tolist() and patch['row']==OUT and patch['address']==list(ADDRESS))
    x=table[KEY]
    src,dst=('after','before') if undo else ('before','after')
    a,b=('to_f32_hex','from_f32_hex') if undo else ('from_f32_hex','to_f32_hex')
    need(h(x.tobytes())==patch[src] and x[OUT,COLS].tobytes().hex()==patch[a])
    words=np.frombuffer(bytes.fromhex(patch[b]),'<f4')
    need(words.shape==(8,) and np.isfinite(words).all())
    y=x.copy()
    y[OUT,COLS]=words
    need(h(y.tobytes())==patch[dst])
    y.flags.writeable=False
    return {**table,KEY:y}

def verify(folder):
    table=load(folder)
    p=Readout((folder/'child.u8').read_bytes(),BASE)
    raw=(folder/'child.f32').read_bytes()
    need(h(raw)==json.loads((C/'DESCENDANTS.json').read_bytes())['score'])
    previous=np.frombuffer(raw,'<f4').reshape(32,1024,28)
    need(np.array_equal(previous[:24]>0,p.array))
    patch=compile_patch(table,p)
    child=apply_patch(table,patch)
    restored=apply_patch(child,patch,undo=True)
    need(restored[KEY].tobytes()==table[KEY].tobytes())
    need(all(table[k] is restored[k] is child[k] for k in table if k!=KEY))
    denied=0
    for obj,fix,undo in [(table,patch,True),(child,patch,False),
                         (table,{**patch,'columns':[0]*8},False),
                         (table,{**patch,'to_f32_hex':'00'*32},False)]:
        try:apply_patch(obj,fix,undo)
        except ValueError:denied+=1
    need(denied==4)
    scores=[]
    for group in range(32):
        values,_=stream(child,group*1024+np.arange(1024))
        print(group,float(abs(values).min()),file=sys.stderr,flush=True)
        scores.append(values)
    score=np.stack(scores)
    bit=(score[:24]>0).astype('u1')
    model=Readout(bit.tobytes(),patch['target'])
    need(np.array_equal(model.decisions,p.decisions))
    need(np.argwhere(bit!=p.array).tolist()==[[20,INDEX,2]])
    need(abs(score[24:]).max()<.01 and abs(score[:24]).min()>.90)
    changes=(score!=previous)
    normal_changes=changes.copy()
    normal_changes[20,INDEX,2]=False
    probes=np.array([20*1024+INDEX,19*1024+5*128+5,20*1024+INDEX-1,20*1024+INDEX+1,
                     21*1024+787,24*1024+INDEX])
    a,_=stream(table,probes)
    b,_=stream(restored,probes)
    c,_=stream(child,probes)
    need(a.tobytes()==b.tobytes() and a[0,2]<-.9 and c[0,2]>.9)
    need(np.array_equal(c[:5]>0,score.reshape(-1,28)[probes[:5]]>0))
    diff=abs(score-previous)
    return dict(patch=patch,edited_f32=8,weight_bytes=32,added_scalars=0,original_tensors=len(table),
                total_addresses=32768,legal_bits=bit.size,margin=float(abs(score[:24]).min()),
                old_slot=float(previous[20,INDEX,2]),new_slot=float(score[20,INDEX,2]),
                flips=int((p.array!=bit).sum()),max_illegal=float(abs(score[24:]).max()),
                illegal_drift=float(diff[24:].max()),neighbor_max=float(diff[normal_changes].max(initial=0)),
                other_legal_logit_changes=int(normal_changes[:24].sum()),
                restored_probes=len(probes),rejected_patches=denied,score_sha=h(score.tobytes()),
                returned_bit=model.read(*ADDRESS).tolist())
if __name__=='__main__':
    if not __debug__:raise ValueError('requires assertions')
    print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=1))
