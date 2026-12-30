"""Independent scalar input projection and Q24 readout reference for the frozen 96 lanes."""
from pathlib import Path
import sys,hashlib,json,math
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from neuron_consumer import qvi as R
from neuron_task import events as E

Q=1<<24


def raw_head(block):
    channels=[[] for _ in range(4)]
    for start in range(12*64,36*64,64):
        stripe=0
        quadrants=[0]*4
        for k,b in enumerate(block[start:start+64]):
            y,x=divmod(k,8)
            quadrants[2*(y//4)+x//4]+=b-128
            stripe+=(-1 if (x+y)%2 else 1)*(b-128)
        for p in range(4):
            channels[p].append(2*quadrants[p]/1024+.02*stripe/512)
    clipped=[]
    for values in channels:
        low=high=(-.25,R.deposit(-.25),[0.]*8,0.)
        peaks=[]
        for drive in values+[0.]:
            high=R.evolve(high,30*(low[0]+.25))
            low=R.evolve(low,drive)
            peaks.append(5*(high[0]+.25))
        mean=math.fsum(peaks)/len(peaks)
        z=math.trunc((4*R.quant(peaks[-1])-9*R.quant(mean))/2)
        signed=(z+2048)//4096
        clipped.append(max(-4096,min(4096,48*signed)))
    return [4096*(sum(R.sign(k,j)*v for j,v in enumerate(clipped))-3*4096) for k in range(10)]


def gate(error):
    return error*1_000_000//(16*Q)


def expected():
    raw=E.packets()[0]
    last=[-3*Q]*10
    values={'reference':[],'forecast':[]}
    width=36*64
    for i in range(96):
        y=raw_head(raw[i*width:(i+1)*width])
        label=[k for k,v in enumerate(y) if v>0]
        for key,prior in [('reference',[0]*10),('forecast',last)]:
            error=max(abs(v-p) for v,p in zip(y,prior))
            values[key].append([label[0] if len(label)==1 else -1,error,gate(error)])
        last=y
    return values


def calibrate():
    stable=[]
    changed=[]
    for context in range(16):
        for old in range(9):
            for new in range(9):
                def one(a,b):
                    outputs=[]
                    for j in range(4):
                        mean,last=R.column(R.sign(a,j),R.sign(b,j),12,1,0,0)
                        z=math.trunc((4*R.quant(last)-9*R.quant(mean))/2)
                        outputs.append(max(-4096,min(4096,48*((z+2048)//4096))))
                    return [4096*(sum(R.sign(k,j)*v for j,v in enumerate(outputs))-3*4096) for k in range(10)]
                before,after=one(context,old),one((context+5)%16,new)
                error=max(abs(v-p) for v,p in zip(after,before))
                row=[context,old,new,error,gate(error)==0,[k for k,v in enumerate(after) if v>0]==[new]]
                (stable if old==new else changed).append(row)
    def h(items):
        return hashlib.sha256(json.dumps(items,separators=(',',':')).encode()).hexdigest()
    if not all(not e and p and hit for _,_,_,e,p,hit in stable) or any(p for *_,p,hit in changed):
        raise ValueError('calibration violated')
    return {'in':len(stable),'out':len(changed),'ece_ppm':0,'far_ppm':0,
            'calibration':h(stable),'ood':h(changed)}


if __name__=='__main__':
    print(calibrate())
    for k,v in expected().items():
        print(k,'max error',max(z[1] for z in v),'min error',min(z[1] for z in v),'in tolerance',sum(z[2]==0 for z in v))
