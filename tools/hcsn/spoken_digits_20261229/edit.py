"""Reassign 16 paired frequency lanes on the CPU. Every original tensor is still streamed and checked."""
import ctypes, json, resource, subprocess, tempfile, time
from hashlib import sha256
from pathlib import Path
import numpy as np
from .front import need,digest,save,load
from ..learn_sizes_20261229.sizes import cache,PINS,HERE
from ..standalone_20261228.hcsn import dct_modes

CONTRAST=.7285917876150405
BATCH=100
KERNEL='f25dd0861f179d2dc29b80d78bf3651b8234a11da4ad96eaf30e4e1e87484e15'


class Edit:
    def __init__(self,m):
        n=m.width
        self.old=m.tensor
        self.scale=L=np.sqrt(n)/8
        C=dct_modes(n,range(1,65))
        need(abs(C@C.T-np.eye(64)).max()<1e-10,'basis')
        self.probe=np.ascontiguousarray(C[32:64]/L,dtype='<f4')
        self.input=np.ascontiguousarray(C[:32].T*L,dtype='<f4')
        rows=np.arange(n)
        sign=(1-2*(rows%2))[:,None]
        fast=(rows%64)<32
        dt=np.where(fast,.91,.135)
        self.clock=np.log((dt-.05)/(1.-dt)).astype('<f4')
        # Preserve the rounded contextual term and the earlier first-layer edit.
        self.drive_delta=np.ascontiguousarray(.4*sign*C[(rows//2)%16]*4/np.sqrt(n)
                            -m.corr['drive'][rows%8],dtype='<f4')
        self.time_delta=-np.ascontiguousarray(m.corr['time'][rows%8],dtype='<f4')
        c=L/(np.sqrt(m.layers)*(n//64)*CONTRAST)
        old=L/(np.sqrt(m.layers)*(n//16)*CONTRAST)
        self.out_delta=np.ascontiguousarray((c*C[32+(rows//2)%32]-
                           old*C[31+(rows//2)%8]).T*sign.T,dtype='<f4')
        self.changes={}
        self.hash=None
        self.count=0

    def get(self,key):
        source=self.old(key)
        z=source
        if key=='input_projection.weight':
            z=self.input
        elif key.startswith('blocks.'):
            _,_,site,kind=key.split('.')
            if kind=='weight' and site!='gate':
                z=source+getattr(self,site+'_delta')
            elif site=='time' and kind=='bias':
                z=self.clock
        if z is not source:
            need(source.shape==z.shape and z.flags.c_contiguous and z.dtype==np.dtype('<f4'),'patch shape')
            if key not in self.changes:
                changed=int((source.view('<u4')!=z.view('<u4')).sum())
                need(changed>0,'null change')
                self.changes[key]=dict(changed=changed,size=z.size,sha=digest(z.data))
        self.hash.update(z.data)
        self.count+=1
        return z


def run(weights,folder,size,old=False):
    start=time.monotonic()
    x=load(folder)
    a=np.concatenate([x,np.sqrt(1-x*x)],axis=-1)
    need(np.max(abs((a*a).sum(-1)-16))<1e-5,'feature norm')
    n,layers,pin=PINS[size]
    label='original' if old else size
    need(not old or size=='0.1B','baseline')
    out=folder/label
    out.mkdir()
    source=HERE/'roll.cpp'
    need(digest(source.read_bytes())==KERNEL,'kernel')
    with tempfile.TemporaryDirectory() as td:
        so=Path(td)/'roll.so'
        subprocess.run(['g++','-O3','-shared','-fPIC',str(source),'-o',str(so)],check=True)
        m=cache(weights,size,ctypes.CDLL(str(so)))
        need(m.width==n and m.layers==layers and m.expected==pin,'model')
        win=Edit(m)
        if not old:
            m.tensor=win.get
        out_rows=[]
        stream=None
        receipts=[]
        for i in range(0,len(x),BATCH):
            start_i=time.monotonic()
            win.hash=sha256()
            win.count=0
            h,heads,states=m.forward(a[i:i+BATCH])
            need(m.last_digest==pin and len(m.used)==len(m.checked)==8*layers+16,'source')
            need(states.shape==(layers,2,BATCH,n) and len(heads)==7,'state')
            observed=pin if old else win.hash.hexdigest()
            need(stream in (None,observed) and old==(pin==observed),'stream')
            need(old or (win.count==len(m.checked) and len(win.changes)==1+layers*4),'edits')
            stream=observed
            read=h@win.probe.T
            cross=np.einsum('btd,kd->btk',h[::10],win.probe,dtype=float,optimize=False)
            err=float(np.max(abs(cross-read[::10])))
            need(err<5e-5 and np.isfinite(read).all(),'projection')
            out_rows.append(read)
            receipts.append(dict(first=i,projection=digest(read.data),numeric_max=err,
                      state=digest(states.data),heads={k:digest(v.data) for k,v in heads.items()},
                      seconds=time.monotonic()-start_i))
            print(label,i,round(receipts[-1]['seconds'],3),flush=True)
            del h,heads,states
        y=np.concatenate(out_rows)
        np.save(out/'codes.npy',y,allow_pickle=False)
        need(np.array_equal(y,np.load(out/'codes.npy',allow_pickle=False)),'readback')
        edits=sum(v['changed'] for v in win.changes.values())
        save(out/'MODEL.json',dict(label=label,base=pin,actual=stream,changed=edits,edits=win.changes,
            shape=[n,layers],parameters=m.counts['parameter_scalars'],tensors=len(m.used),
            readout_parameters=win.probe.size,readout=digest(win.probe.data),front=digest(x.data),
            implementation=digest(Path(__file__).read_bytes()),output=digest(y.data),
            receipts=receipts,seconds=time.monotonic()-start,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
