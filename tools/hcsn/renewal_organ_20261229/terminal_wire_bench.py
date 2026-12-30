"""Archive transport and receiver-only corrections on the original frozen subsets."""
import sys,json,os
from pathlib import Path
from collections import Counter
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from terminal_wire import np,MID,Q,SHIFT,need,send,receive,check_packet
import phase_packets as cp
from phase_repair import repair
from natural_edit import dataset,PINS,read,torch
from slot_core import decode
from phase_core import dct

def image_check(x,packet):
    y=cp.legacy(packet)
    old=np.mean((x-y)**2,axis=1)
    report={'initial':float(old.mean())}
    cumulative=np.zeros(len(x))
    for it in range(1,9):
        revised,lo=repair(packet,y)
        errors=np.mean((x-revised)**2,axis=1)
        inc=np.mean((x-y)**2,axis=1)-errors
        cumulative+=lo
        need(np.all(inc>=lo) and np.all(old-errors>=cumulative),'per-item inequality')
        if it in (1,2,4,8):
            report[str(it)]=dict(global_mse=float(errors.mean()),
                better=int(np.sum(old>errors)),worse=int(np.sum(old<errors)),
                lower=float(cumulative.mean()),minimum_slack=float(np.min(old-errors-cumulative)))
        y=revised
    return report

def run(weights,inputs,previous,audio,out):
    out.mkdir(mode=0o700)
    with np.load(previous/'image_parameter.npz',allow_pickle=False) as z:
        need(np.array_equal(cp.W,z['write']) and np.array_equal(cp.A*cp.SCALE,z['read']),'weights')
    with np.load(audio/'frame.npz',allow_pickle=False) as z:
        need(np.array_equal(dct(64,range(64)),z['matrix']),'speech weights')
    lim=F(28*3*Q,8*64)*F(63,64)**27+28*2
    need(lim<SHIFT,'image 22-bit bound')
    result={}
    counts=Counter()
    passed=True
    for kind in ('image','speech'):
        nm=kind+'.config.json'
        conf=json.loads(read(weights/nm,PINS[nm]))
        records={}
        sequence=0
        for key,data,mask in dataset(inputs,kind,conf):
            image=kind=='image'
            source=previous/('image_'+key+'.npz') if image else audio/(key+'.npz')
            with np.load(source,allow_pickle=False) as z:orig=z['main' if image else 'b']
            need(orig.shape==(len(data),64),'count')
            frames=[]
            for j,a in enumerate(orig):
                packet=send(a,kind,sequence+j)
                counts.update(check_packet(packet,a,kind,sequence+j,j<4))
                frames.append(packet)
            body=b''.join(frames)
            link=out/(kind+'_'+key+'.bin')
            with link.open('xb') as f:f.write(body)
            body=link.read_bytes()
            need(len(body)==len(orig)*192,'exact wire length')
            recovered=np.stack([receive(body[j*192:(j+1)*192],kind,sequence+j) for j in range(len(orig))])
            sequence+=len(orig)
            need(np.array_equal(recovered,orig),'equal state')
            x=data.double().numpy()
            r=dict(packets=len(orig),bytes_written=len(body),different_words=int(np.sum(recovered!=orig)))
            if image:
                r['repair']=report=image_check(x,cp.words(recovered))
                if key!='train':passed=passed and report['1']['global_mse']<report['initial']
            else:
                y=decode(recovered,dct(64,range(64)))
                r['mse']=float(np.mean(((x-y)**2)[mask.numpy()]))
            records[key]=r
        result[kind]=records
    a=MID+np.arange(64)
    b=cp.words(a[None])
    need(not np.array_equal(a,cp.restore(b[3:6]+b[:3]+b[6:])[0]),'unprotected swap')
    return dict(splits=result,repair_pass=passed,counts=dict(counts),image_bound=float(lim),
        original_encoder_calls=0,unprotected_swap_detected_by_legacy=False,
        perfect_knowledge_of_erasure_positions=True,authorized_for_external_use=False)
if __name__=='__main__':
    torch.set_num_threads(1)
    print(json.dumps(run(*(Path(k).resolve() for k in sys.argv[1:])),indent=2,sort_keys=True,allow_nan=False))
