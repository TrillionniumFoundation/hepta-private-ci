"""Bounded owned CURRENT/BEST custody; no scientific or provider authority."""
from fractions import Fraction
import io
import os
from pathlib import Path
import time
import zipfile

from records import Records, encoded, parsed, sha, sync_directory

CURRENT_CAP = 4 << 20
BEST_CAP = 4 << 20


def jsonable(value):
    if isinstance(value,Fraction):
        return dict(numerator=str(value.numerator),denominator=str(value.denominator))
    if isinstance(value,dict):return {str(k):jsonable(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [jsonable(v) for v in value]
    return value


class RayRecords(Records):
    def __init__(self,root,np,fit,work,source_work,budget):
        super().__init__(root,np)
        self.fit,self.work,self.source_work,self.budget=fit,work,source_work,budget
        self.current={};self.best=None;self.best_identity=None;self.point_index=None;self.raw_write_unknown=False

    def raw(self,name,body):
        if Path(name).name!=name or not name or len(body)>CURRENT_CAP:
            raise ValueError('one bounded owned raw file')
        if self.raw_write_unknown:raise RuntimeError('prior raw write unknown; no retry')
        self.room(len(body));path=self.root/name;self.raw_write_unknown=True
        with path.open('xb') as stream:
            stream.write(body);stream.flush();os.fsync(stream.fileno())
        sync_directory(self.root)
        if path.read_bytes()!=body:raise ValueError('whole owned raw readback')
        self.raw_write_unknown=False
        return dict(bytes=len(body),sha256=sha(body))

    def begin(self,index,metadata,head,model):
        if self.current or self.point_index is not None:
            raise RuntimeError('previous point prefix not retired; no retry')
        if type(index)is not int or not 0<=index<=16 or len(model)>256<<10:
            raise ValueError('bounded point/model')
        self.point_index=index
        self.scope=dict(fit=self.fit,point=index)
        self.frame(self.fit,'POINT_HEAD',jsonable(metadata),dict(head=head,model_gzip=self.np.frombuffer(model,dtype='u1')))
        model_pin=self.current_blob('MODEL.json.gz',model)
        return self.root/('CURRENT_'+str(index)+'_MODEL.json.gz'),model_pin

    def current_blob(self,name,body):
        if self.point_index is None:raise RuntimeError('no current point')
        filename='CURRENT_'+str(self.point_index)+'_'+name
        if filename in self.current:raise ValueError('no current overwrite')
        if sum(x['bytes'] for x in self.current.values())+len(body)>CURRENT_CAP:
            raise OverflowError('complete current point cap')
        item=self.raw(filename,body)
        self.current[filename]=item
        self.event('CURRENT_DURABLE',dict(path=filename,**item))
        return item

    def arrays(self,name,metadata,arrays):
        if any(not isinstance(a,self.np.ndarray) or a.dtype.hasobject for a in arrays.values()):
            raise ValueError('complete nonobject arrays')
        words={k:dict(dtype=a.dtype.str,shape=list(a.shape),bytes=a.nbytes,sha256=sha(a.tobytes(order='C')))
               for k,a in arrays.items()}
        buf=io.BytesIO()
        self.np.savez_compressed(buf,_record=self.np.frombuffer(encoded(dict(metadata=jsonable(metadata),arrays=words)),dtype='u1'),**arrays)
        saved=self.current_blob(name,buf.getvalue())
        return dict(file=saved,arrays=words)

    def call(self,label,fn,capture=None):
        self.work[label+'_attempted']=self.work.get(label+'_attempted',0)+1
        self.event('OPERATION_INTENT',dict(operation=label,work=dict(self.work),source_work=dict(self.source_work)))
        cpu,wall=time.process_time(),time.monotonic()
        try:
            self.budget();value=fn()
            self.work[label+'_completed']=self.work.get(label+'_completed',0)+1
            if capture is not None:capture(value)
            return value
        finally:
            row=self.phase_costs.setdefault(label,dict(cpu_seconds=0.,wall_seconds=0.,calls=0))
            row['cpu_seconds']+=time.process_time()-cpu;row['wall_seconds']+=time.monotonic()-wall;row['calls']+=1
            self.event('OPERATION_RETURNED_OR_FAILED',dict(operation=label,work=dict(self.work),source_work=dict(self.source_work),
                cost=dict(row),scope='Inclusive call and synchronous capture; not additive to whole process cost'))

    def finish_point(self,metadata,is_best):
        if self.point_index is None:raise RuntimeError('no current point')
        # All numerical returns have been captured before this complete point record.
        index=self.point_index
        self.frame(self.fit,'POINT_COMPLETE',jsonable(metadata),{})
        if is_best:
            members={n:(self.root/n).read_bytes() for n in self.current}
            if any(dict(bytes=len(b),sha256=sha(b))!=self.current[n] for n,b in members.items()):
                raise ValueError('current prefix changed')
            buf=io.BytesIO()
            with zipfile.ZipFile(buf,'w',compression=zipfile.ZIP_STORED) as archive:
                for n,b in members.items():archive.writestr(n,b)
                archive.writestr('POINT.json',encoded(jsonable(metadata)))
                archive.writestr('MEMBERS.json',encoded(self.current))
            body=buf.getvalue()
            if len(body)>BEST_CAP:raise OverflowError('complete best cap')
            pending='BEST_PENDING.zip';new=self.raw(pending,body)
            with zipfile.ZipFile(io.BytesIO(body)) as archive:
                if archive.testzip() is not None or set(archive.namelist())!=set(members)|{'POINT.json','MEMBERS.json'}:
                    raise ValueError('best complete archive')
                for n,b in members.items():
                    if archive.read(n)!=b:raise ValueError('best whole member bytes')
            final=self.root/'BEST.zip'
            if self.best_identity is None:
                if final.exists():raise ValueError('foreign best file')
            else:
                stat=final.stat()
                if (stat.st_dev,stat.st_ino)!=self.best_identity or dict(bytes=stat.st_size,sha256=sha(final.read_bytes()))!=self.best:
                    raise ValueError('owned previous best changed')
            self.event('BEST_REPLACEMENT_INTENT',dict(point=index,previous=self.best,new=new))
            os.replace(self.root/pending,final);sync_directory(self.root)
            stat=final.stat();self.best_identity=(stat.st_dev,stat.st_ino);self.best=new
            if final.read_bytes()!=body:raise ValueError('best replacement ACK')
            self.event('BEST_DURABLE',dict(point=index,**new))
        # Full old best/current arrays may retire only after complete point and new best ACK.
        # Every point head, all score/policy hashes, complete metrics/certificates stay in frames.
        self.event('CURRENT_RETIRE_INTENT',dict(point=index,members=dict(self.current),replaced_best=is_best))
        for n,expected in list(self.current.items()):
            path=self.root/n
            if dict(bytes=path.stat().st_size,sha256=sha(path.read_bytes()))!=expected:
                raise ValueError('current member changed before retirement')
            path.unlink()
        sync_directory(self.root)
        self.event('CURRENT_RETIRED',dict(point=index))
        self.current={};self.point_index=None

    def frontier(self,index,state,stage):
        self.frame(self.fit,'FRONTIER',dict(index=index,stage=stage,state=jsonable(state)),{})

