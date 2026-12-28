"""Small bounded journal and lossless archive for future strict evaluation."""
import hashlib,json,os,zipfile
from pathlib import Path
from fractions import Fraction
import profile as P
from de_contract import Files,encoded,digest,read_exact,syncdir
def projection(value):
    if type(value) is Fraction:return {'$ratio':[str(value.numerator),str(value.denominator)]}
    if hasattr(value,'le') and type(value.le) is str:return {'$f64':value.le}
    if type(value) is tuple:return {'$tuple':[projection(x) for x in value]}
    if type(value) is list:return [projection(x) for x in value]
    if type(value) is dict:return {k:projection(x) for k,x in value.items()}
    if value is None or type(value) in (str,int,bool):return value
    raise TypeError('Complete word/fraction-safe record projection required')
class Journal:
    def __init__(self,root,guard):
        self.store=Files(root);self.guard=guard;self.count=0;self.records=[]
    def raw(self,name,data,kind):
        self.guard()
        if self.store.total+len(data)>P.EVIDENCE_CAP:raise ValueError('Complete evidence budget')
        return self.store.put(name,data,kind)
    def keep(self,label,value):
        self.guard()
        if self.count>=P.MAX_RECORDS:raise ValueError('Fixed journal record cap')
        raw=encoded(projection(value))
        if len(raw)>P.RECORD_CAP:raise ValueError('Complete call record exceeds declared cap')
        self.count+=1
        info=self.raw('records/%03d.%s.json'%(self.count,label),raw,'complete_call_record')
        self.records.append(dict(info,sequence=self.count,label=label))
        return info
    def call(self,label,request,fn,trace):
        req=self.keep(label+'.request',request)
        try:returned=fn()
        except BaseException as primary:
            try:self.keep(label+'.failure',{'request':req,'exception':{'type':type(primary).__name__,'message':str(primary)},'trace':trace.saved()})
            except BaseException as secondary:primary.add_note('Complete failure retention unavailable: '+repr(secondary))
            raise
        # Every complete return+trace is retained before success assertions.
        rec=self.keep(label+'.return',{'request':req,'value':returned,'trace':trace.saved()})
        return returned,rec
def archive(root,guard):
    root=Path(root)
    files=sorted(p for p in root.rglob('*') if p.is_file())
    if any(p.is_symlink() for p in files) or len(files)>450 or sum(p.stat().st_size for p in files)>P.EVIDENCE_CAP:raise ValueError('Complete prefix namespace/size')
    zip_path=root.with_suffix('.original.zip')
    manifest=[]
    with zipfile.ZipFile(zip_path,'x',zipfile.ZIP_DEFLATED) as z:
        for p in files:
            guard();name=p.relative_to(root).as_posix()
            z.write(p,name);raw_hash=hashlib.sha256();size=0
            with p.open('rb') as f:
                while True:
                    b=f.read(1024*1024)
                    if not b:break
                    guard();raw_hash.update(b);size+=len(b)
            manifest.append({'path':name,'bytes':size,'sha256':raw_hash.hexdigest()})
    guard()
    if zip_path.stat().st_size>P.ZIP_CAP:raise ValueError('Whole ZIP cap')
    fd=os.open(zip_path,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    syncdir(zip_path.parent)
    with zipfile.ZipFile(zip_path) as z:
        if z.namelist()!=[x['path'] for x in manifest]:raise ValueError('Archive namespace')
        for info in manifest:
            guard();h=hashlib.sha256();total=0
            with z.open(info['path']) as f:
                while True:
                    b=f.read(1024*1024)
                    if not b:break
                    guard();h.update(b);total+=len(b)
            if total!=info['bytes'] or h.hexdigest()!=info['sha256']:raise ValueError('Full member SHA/CRC/EOF')
    h=hashlib.sha256()
    with zip_path.open('rb') as f:
        while True:
            b=f.read(1024*1024)
            if not b:break
            guard();h.update(b)
    return {'path':str(zip_path),'bytes':zip_path.stat().st_size,'sha256':h.hexdigest(),'members':manifest,
        'all_members_complete_SHA_CRC_EOF':True}
