"""Durable fixed-count evidence parts, each below the private profile file cap."""
import hashlib,json,os,resource,time,zipfile
from pathlib import Path

PARTS=20
CAP=3*1024**2

def encoded(value):return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()
def pin(raw):return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest())

class Evidence:
    def __init__(self,root,summary):
        self.root=Path(root).resolve();self.summary=summary
        self.parts=[{} for _ in range(PARTS)];self.locations={};self.used=[0]*PARTS
        for i in range(PARTS):self.flush(i)
        self.flush_summary()

    def atomic(self,name,raw):
        assert len(raw)<=4*1024**2
        temporary=self.root/(name+'.tmp')
        with temporary.open('wb') as stream:
            stream.write(raw);stream.flush();os.fsync(stream.fileno())
        os.replace(temporary,self.root/name)
        fd=os.open(self.root,os.O_RDONLY);os.fsync(fd);os.close(fd)

    def image(self,part):
        import io
        files=dict(part);files['MANIFEST.json']=encoded({n:pin(raw) for n,raw in files.items()})
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,'w',zipfile.ZIP_STORED,allowZip64=False) as archive:
            for name,raw in sorted(files.items()):
                item=zipfile.ZipInfo(name,(1980,1,1,0,0,0));item.create_system=3;item.external_attr=0o100600<<16
                archive.writestr(item,raw)
        return stream.getvalue()

    def flush(self,index):
        self.atomic('EVIDENCE_%02d.zip'%index,self.image(self.parts[index]))

    def add(self,name,raw):
        relative=Path(name)
        assert not relative.is_absolute() and '..' not in relative.parts
        assert name not in self.locations and len(raw)<=CAP
        slots=[PARTS-1] if name in ('RESULT.json','FAILURE_RECEIPT.json') else range(PARTS-1)
        selected=None
        for index in slots:
            if self.used[index]+len(raw)>CAP:continue
            proposed=dict(self.parts[index]);proposed[name]=raw
            image=self.image(proposed)
            if len(image)<=4*1024**2:
                selected=(index,proposed,image);break
        assert selected is not None,'bounded evidence capacity exhausted; failure part remains reserved'
        index,proposed,image=selected
        self.atomic('EVIDENCE_%02d.zip'%index,image)
        self.parts[index]=proposed;self.used[index]+=len(raw);self.locations[name]=index
        self.flush_summary()
        return dict(file=name,part=index,**pin(raw))

    def flush_summary(self):
        child=resource.getrusage(resource.RUSAGE_CHILDREN)
        self.summary.update(evidence_files=len(self.locations),evidence_bytes=sum(self.used),
            observed_total_CPU_seconds=time.process_time()+child.ru_utime+child.ru_stime)
        self.summary['new_worlds']=self.summary.get('counts',{}).get('accepted_worlds',0)
        if self.summary.get('counts',{}).get('entropy_calls',0)==1:self.summary['entropy_call_bound']=[1,1]
        self.atomic('SUMMARY.json',encoded(self.summary))

    def bind_writes(self,science_root,common,io_tools):
        science_root=Path(science_root).resolve()
        def wrap(function):
            def save(root,name,value,binary=False):
                result=function(root,name,value,binary=binary)
                if Path(root).resolve()==science_root:self.add(str(name),(science_root/name).read_bytes())
                return result
            return save
        common.create=wrap(common.create);io_tools.save=wrap(io_tools.save)

def full_feature_qualification(I,model,cases,expected,np):
    actor=I.Actor(model);H=[];outputs=[];masks=[];actions=[];before=time.process_time()
    for case in cases:
        mapping=I.planning['enumerate_states'](I.ctx,case['public'],True,5461)
        states=sorted(mapping.values(),key=lambda state:state['tick']);assert len(states)==case['states']
        for state in states:
            mask=I.ctx.legal(case['public'],state);mass,bank,public=actor.represent(case['public'],state)
            h=np.tanh(actor.network['w1']@np.r_[public,mass,bank]+actor.network['b1'])
            H.append(np.r_[h,1.]);outputs.append(actor.network['w2']@h+actor.network['b2'])
            prediction=actor.predict(case['public'],state)
            actions.append(int(np.argmax(np.where(mask,prediction['q'],-np.inf))));masks.append(mask)
    H=np.asarray(H,dtype='<f8');out=np.asarray(outputs,dtype='<f8');actions=np.asarray(actions,dtype='u1');masks=np.asarray(masks,dtype='u1')
    belief=1/(1+np.exp(-np.clip(out[:,3],-700,700)))
    scores=np.column_stack((np.zeros(len(out)),out[:,:3],1-2*belief,2*belief-1))
    actual={n:pin(a.tobytes()) for n,a in dict(H=H,out=out,actions=actions,masks=masks,scores=scores).items()}
    assert actual==expected,'full original Actor representation differs; no fresh entropy permitted'
    return dict(completed=True,states=len(out),array_pins=actual,full_Actor_predict_calls=len(out),
        explicit_representation_calls=len(out),nested_representation_calls_in_predict=len(out),
        CPU_seconds=time.process_time()-before,confirmation_worlds=0,new_worlds=0)
