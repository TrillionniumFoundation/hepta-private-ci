"""Independent functional test. Materialize the two-column weight edit, then reverse it.
No mutation of the released arrays or packets. No score or label fitting.
"""
import hashlib,json,struct,sys
from pathlib import Path
import numpy as np
import repair as R
from package_head import receiver,load
import micro,digit_listener as dl
from waveform import pin,need

SWAP=[0,1,2,3,4,5,8,7,6,9]


def reduced(packet):
    # Restore the published LST1 form from its verified L8R1 extension.
    prior,p=R.unwrap(packet)
    raw=packet[:1120]
    body=b'LST1'+raw[4:60]+struct.pack('<3f',.96,30.,3775.)+raw[72:]
    original=body+hashlib.sha256(body).digest()
    need(pin(original)=='da6c6dffd8ecb5fb23c551c45e5cdd3257aded76c592a676b84cb4d257bb3ae2')
    return original


def small_edit(packet):
    # Class-major six-bit lanes. Each class occupies 96 full bytes; scales and biases are distinct.
    micro.decode(packet)
    body=bytearray(packet[:1120])
    for base,width in ((80,4),(120,4),(160,96)):
        left=slice(base+6*width,base+7*width)
        right=slice(base+8*width,base+9*width)
        body[left],body[right]=body[right],body[left]
    return bytes(body)+hashlib.sha256(body).digest()


def main_edit(w):
    alt=np.array(w,dtype='<i2',copy=True,order='C')
    alt[:,6]=w[:,8]
    alt[:,8]=w[:,6]
    return alt


class Views:
    def __init__(self,head):
        self.ctrl=receiver(head)
        self.head=head
        if head=='small':
            old=reduced(load('L8R1.b64'))
            candidate=small_edit(old)
            back=small_edit(candidate)
            self.alt=micro.Micro(candidate)
            need(np.array_equal(self.alt.cfg[5],self.ctrl.reader.cfg[5][:,SWAP]))
            need(np.array_equal(self.alt.cfg[6],self.ctrl.reader.cfg[6][SWAP]))
            units=int((self.alt.cfg[5]!=self.ctrl.reader.cfg[5]).sum())
        else:
            w=self.ctrl.reader.weights
            new=main_edit(w)
            need(np.array_equal(new,w[:,SWAP]))
            old=w.tobytes()
            candidate=new.tobytes()
            back=main_edit(new).tobytes()
            self.alt=dl.Listener()
            new.flags.writeable=False
            self.alt.weights=new
            units=int((w!=new).sum())
        need(back==old)
        self.meta=dict(original=pin(old),alternate=pin(candidate),restored=pin(back),
                       changed_bytes=sum(x!=y for x,y in zip(old,candidate,strict=True)),changed_weights=units)

    def replay(self,waves):
        x=self.ctrl.reader
        z,d,ok=x.score(waves)
        e=np.stack([R.observe(w,self.ctrl.fields)for w in waves])
        expected,issued,trigger=R.edit(z,d,e,self.ctrl.fields)
        # Re-evaluate from input waveforms through the edited readout, without output swaps.
        u=z.copy()
        v=d.copy()
        changed=[w for w,b in zip(waves,trigger)if b]
        if changed:
            new,cand,gate=self.alt.score(changed)
            need(np.array_equal(gate,ok[trigger]))
            u[trigger]=new
            v[trigger]=cand
        need(np.array_equal(expected,u)and np.array_equal(issued,v))
        top=u.argmax(1)
        evidence=np.column_stack((top,v,trigger)).astype('i1')
        return dict(score_slots=u.size,switched=int(trigger.sum()),emitted=int((trigger&(v>=0)).sum()),
                    digest=pin(evidence.tobytes()),different=0)


def replay(folder,pred):
    import new_material as src
    import offer_ready as offer
    src.verify()
    waves,_,meta=offer.collect(folder)
    locked=json.loads((pred/'PREDICT.json').read_bytes())
    need(all(locked[k]==v for k,v in meta.items()))
    views={name:Views(name)for name in ('native','small')}
    result={'weights':{k:v.meta for k,v in views.items()}}
    for key in ('clean','noise','padding','faster','slower'):
        inputs=offer.altered(waves,key)
        records={}
        for name,engine in views.items():
            curr=engine.replay(inputs)
            need(curr['digest']==locked['predictions'][key+'_'+name+'_main'])
            records[name]=curr
        result[key]=records
    return result


if __name__=='__main__':
    print(json.dumps(replay(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
