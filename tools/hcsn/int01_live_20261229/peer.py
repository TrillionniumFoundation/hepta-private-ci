"""One CPU worker handling only its parent's bounded fixture request stream."""
import base64
import json
from pathlib import Path
import sys
import time
import zlib

Q=1<<24


def sha(payload):
    return sha256(payload).hexdigest()


def canonical(data):
    return json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def resource(key):
    return next(int(line.split()[1])*1024 for line in Path('/proc/self/status').read_text().splitlines()
                if line.startswith(key+':'))


def check_f32(a,shape):
    require(a.shape==shape and a.dtype==np.dtype('<f4') and np.isfinite(a).all(),'invalid F32 tensor')


def stamp(state,forecast):
    h=sha256(b'hcsn.frame.f32.q24.v1')
    if state is not None:
        h.update(np.ascontiguousarray(state,dtype='<f4').data)
    h.update(np.asarray(forecast,dtype='<i8').data)
    return h.hexdigest()


def unpack(key):
    raw=zlib.decompress(base64.b64decode(MATERIAL[key],validate=True))
    require(sha(raw)==MATERIAL[key+'_sha256'],'payload')
    return np.frombuffer(raw,dtype='<f4')


class Engine(PhysicalModel):
    def __init__(self):
        self.size=MATERIAL['size']
        self.width,self.layers=SIZES[self.size]
        factor=unpack('factor').reshape(4,self.width)
        self.tensors={}
        self.used=set()
        self.modified=set()
        self.edited={'blocks.0.drive.weight'}
        self.generation=1
        for name,w,b in emit(self.size,basis(self.width)):
            if name=='blocks.0.drive':
                install(w,factor)
            self.tensors[name+'.weight']=w
            self.tensors[name+'.bias']=b
        self.seal(1)

    def seal(self,generation):
        full=sha256()
        readout=sha256()
        for name,t in self.tensors.items():
            require(t.flags.c_contiguous and t.dtype.str=='<f4','physical storage')
            full.update(t.data)
            if name.startswith('heads.'):
                readout.update(t.data)
            t.setflags(write=False)
        self.weights=full.hexdigest()
        self.heads=readout.hexdigest()
        require([self.weights,self.heads]==MATERIAL['ids'][generation-1],'physical identity')
        self.generation=generation

    def switch(self):
        require(self.generation==1,'already switched')
        row=unpack('patch')
        require(len(row)==self.width+1 and np.isfinite(row).all(),'PRED layout')
        for k,v in [('weight',row[:-1]),('bias',row[-1])]:
            name='heads.PRED.'+k
            t=self.tensors[name].copy()
            t[0]=v
            self.tensors[name]=t
        self.seal(2)

    def tensor(self,k):
        self.used.add(k)
        if k in self.edited:
            self.modified.add(k)
        return self.tensors[k]

    def score(self,h):
        hidden=quant(h[0,0])
        scores=[]
        for role in HEADS:
            w,b=[self.tensors[f'heads.{role}.'+k] for k in ('weight','bias')]
            scores.extend(project(np.r_[a,c],hidden) for a,c in zip(w,b))
        require(len(scores)==28 and max(map(abs,scores))<=8*Q,'readout')
        return scores


class Stream:
    def __init__(self):
        self.state=None
        self.forecast=[0]*8
        self.commits=0
        self.calls=0
        self.pending=None
        self.anchor='0'*64
        self.model=None

    def reply(self,msg):
        def refused(reason):
            return dict(ok=False,reason=reason,calls=self.calls,commits=self.commits)
        kind=msg.get('op')
        if kind=='ack':
            if self.pending is None:
                return refused('no pending frame')
            state,forecast,seal=self.pending
            if (msg.get('seal')!=seal or msg.get('anchor') in (None,self.anchor,'0'*64)
                or len(msg['anchor'])!=64 or msg.get('partitions')!=7):
                return refused('receipt')
            self.anchor=msg['anchor']
            self.state=state
            self.forecast=forecast
            self.pending=None
            self.commits+=1
            return dict(ok=True,calls=self.calls,commits=self.commits,state=stamp(state,forecast))
        if kind=='finish':
            return dict(ok=self.pending is None and self.commits==self.calls==4,
                        commits=self.commits,calls=self.calls,anchor=self.anchor)
        if kind!='prepare' or self.pending is not None or self.commits>=4:
            return refused('order')
        gen,index=1+self.commits//2,1+self.commits%2
        if (msg.get('generation')!=gen or msg.get('index')!=index or msg.get('prior')!=self.anchor
            or [msg.get('weights'),msg.get('heads')]!=MATERIAL['ids'][gen-1]):
            return refused('binding')
        values=msg.get('input_q24')
        if not isinstance(values,list) or len(values)!=32 or any(type(x)!=int or abs(x)>Q for x in values):
            return refused('inputs')
        before=stamp(self.state,self.forecast)
        start=time.perf_counter_ns()
        if self.model is None:
            self.model=Engine()
        if gen!=self.model.generation:
            self.model.switch()
        ready=time.perf_counter_ns()
        x=(np.asarray(values,dtype='<f4')/np.float32(Q)).reshape(1,1,32)
        h,_,state=self.model.forward(x,self.state)
        scores=self.model.score(h)
        forecast=[2*x-Q for x in scores[8:12]]+scores[4:8]
        require(max(map(abs,forecast))<=8*Q,'forecast')
        t=time.perf_counter_ns()
        self.calls+=1
        rec=dict(ok=True,generation=gen,index=index,input_q24=values,weights=self.model.weights,
                 heads=self.model.heads,scores_q24=scores,prediction_q24=self.forecast,
                 before=before,after=stamp(state,forecast),hidden=dig(h),state=dig(state),
                 latency_micros=(t-start+999)//1000,forward_micros=(t-ready+999)//1000,
                 observed_memory_bytes=resource('VmRSS'),process_peak_bytes=resource('VmHWM'))
        key=sha(canonical(dict(response=rec,prior=self.anchor)))
        rec['seal']=key
        self.pending=(state,forecast,key)
        return rec


def serve():
    stream=Stream()
    for _ in range(64):
        line=sys.stdin.buffer.readline(8193)
        if not line:
            return
        require(len(line)<=8192 and line.endswith(b'\n'),'message length')
        msg=json.loads(line)
        reply=stream.reply(msg)
        sys.stdout.buffer.write(canonical(reply)+b'\n')
        sys.stdout.buffer.flush()
        if msg.get('op')=='finish' and reply['ok']:
            return


if __name__=='__main__':
    serve()
