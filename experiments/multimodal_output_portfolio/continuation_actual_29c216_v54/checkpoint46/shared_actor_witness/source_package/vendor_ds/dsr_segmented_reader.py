"""Independent read-only two-file logical stream; no writer/project import."""
from pathlib import Path
import hashlib,json,os,stat,struct
FORMAT='ndu.segmented-logical-zip.v1'
MANIFEST_CAP=1<<20
MAX_READ=1<<30
BLOCK=1<<20
def require(ok,message):
    if not ok:raise ValueError(message)
def token(s):return [s.st_dev,s.st_ino,s.st_mode,s.st_uid,s.st_nlink,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
def pin(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def digest(x):
    require(type(x) is str and len(x)==64 and all(c in '0123456789abcdef' for c in x),'Complete SHA256');return x
def parse(raw):
    def pairs(items):
        out={}
        for k,v in items:require(k not in out,'Duplicate manifest key');out[k]=v
        return out
    return json.loads(raw,object_pairs_hook=pairs,
        parse_float=lambda x:(_ for _ in ()).throw(ValueError('No decimal numbers in integer archive manifest')),
        parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Nonfinite manifest scalar')))
def open_exact(path,cap):
    p=Path(path)
    require(p.is_absolute() and p.resolve(strict=True)==p,'Exact nonsymlink segment path')
    fd=os.open(p,os.O_RDONLY|os.O_CLOEXEC|os.O_NOFOLLOW|os.O_NONBLOCK)
    try:
        s=os.fstat(fd)
        require(stat.S_ISREG(s.st_mode) and s.st_uid==os.geteuid() and s.st_nlink==1
            and 0<=s.st_size<=cap and token(s)==token(p.stat()),'Owned bounded regular original')
        return fd,token(s)
    except BaseException:os.close(fd);raise

def ordinary_zip_tail(stream,member_count):
    """Independently read the logical single-disk EOF and directory boundaries."""
    length=stream.length
    require(type(member_count) is int and 0<member_count<=900256 and length>=22,
        'Finite nonempty original ZIP member count')
    stream.seek(length-22);raw=stream.read(22)
    require(len(raw)==22,'Whole final ordinary EOCD')
    sig,disk,cd_disk,count_disk,count,size,offset,comment=struct.unpack('<4s4H2IH',raw)
    require(sig==b'PK\x05\x06' and disk==cd_disk==0 and count_disk==count and comment==0,
        'Logical archive is one ordinary disk with an empty comment and exact EOF')
    if count==member_count and offset+size==length-22:
        closing=22
    else:
        require(length>=98,'Whole ZIP64 final records')
        stream.seek(length-42);r=stream.read(20)
        loc_sig,loc_disk,loc_at,total_disks=struct.unpack('<4sLQL',r)
        require(loc_sig==b'PK\x06\x07' and loc_disk==0 and total_disks==1
            and 0<=loc_at==length-98,'Exact single-disk ZIP64 locator and fixed record extent')
        stream.seek(loc_at);r=stream.read(56)
        z=struct.unpack('<4sQ2H2L4Q',r)
        require(z[0]==b'PK\x06\x06' and z[1]==44 and z[4]==z[5]==0
            and z[6]==z[7]==member_count and z[8]+z[9]==loc_at,
            'Complete ZIP64 central directory ends immediately before its closing record')
        require(count==min(member_count,65535) and size==min(z[8],0xffffffff)
            and offset==min(z[9],0xffffffff),'Ordinary and ZIP64 records agree word for word')
        size,offset,closing=z[8],z[9],98
    require(0<offset and 0<size and offset+size+closing==length,
        'Finite central-directory region and no appended or prepended multi-disk wrapper')
    return {'central_directory_offset':offset,'central_directory_bytes':size,
        'closing_bytes':closing,'single_disk':True,'comment_bytes':0,'exact_logical_eof':True}

class SegmentedReader:
    def __init__(self,expected,parts_spec,logical_cap,check):
        self.check=check;self.closed=False;self.fds=[];self.part_tokens=[];self.pos=0
        self.manifest_fd=None;self.expected=expected
        require(type(expected) is dict and set(expected)=={'format','path','bytes','sha256','manifest'}
            and expected['format']==FORMAT and type(expected['bytes']) is int
            and 22<=expected['bytes']<=logical_cap,'Explicit complete logical archive descriptor')
        digest(expected['sha256'])
        require(type(expected['manifest']) is dict and set(expected['manifest'])=={'bytes','sha256'}
            and type(expected['manifest']['bytes']) is int
            and 0<expected['manifest']['bytes']<=MANIFEST_CAP,'Separate physical manifest pin')
        digest(expected['manifest']['sha256'])
        try:
            self.manifest_fd,self.manifest_token=open_exact(expected['path'],MANIFEST_CAP)
            chunks=[];total=0
            while True:
                check();raw=os.read(self.manifest_fd,min(BLOCK,MANIFEST_CAP+1-total))
                if not raw:break
                chunks.append(raw);total+=len(raw);require(total<=MANIFEST_CAP,'Manifest EOF cap')
            self.manifest_raw=b''.join(chunks)
            require(pin(self.manifest_raw)==expected['manifest']
                and token(os.fstat(self.manifest_fd))==self.manifest_token
                and total==self.manifest_token[5],'Complete pinned unchanged manifest')
            m=parse(self.manifest_raw);self.manifest=m
            require(type(m) is dict and set(m)=={'schema','complete','logical_format','logical','split','cap',
                'source_manifest_sha256','binding_sha256','parts','write_budget'}
                and m['schema']==FORMAT+'.manifest' and m['complete'] is True
                and m['logical_format']=='single-disk-ZIP_STORED'
                and type(m['logical']) is dict and set(m['logical'])=={'bytes','sha256'}
                and type(m['logical']['bytes']) is int
                and m['logical']=={'bytes':expected['bytes'],'sha256':expected['sha256']}
                and type(m['cap']) is int and m['cap']==logical_cap,'Complete ordinary logical ZIP manifest')
            digest(m['source_manifest_sha256']);digest(m['binding_sha256'])
            require(type(parts_spec) is list and len(parts_spec)==2
                and all(type(p) is dict and set(p)=={'ordinal','volume','path','offset','cap'} for p in parts_spec)
                and [p['ordinal'] for p in parts_spec]==[0,1]
                and [p['volume'] for p in parts_spec]==['data','home']
                and all(type(p[k]) is int for p in parts_spec for k in ('ordinal','offset','cap'))
                and parts_spec[0]['offset']==0 and parts_spec[0]['cap']>0
                and parts_spec[1]['offset']==parts_spec[0]['cap'] and parts_spec[1]['cap']>0
                and sum(p['cap'] for p in parts_spec)==logical_cap,'Fixed source-owned two-part specification')
            self.split=parts_spec[0]['cap'];self.length=expected['bytes'];self.cap=logical_cap
            require(type(m['split']) is int and m['split']==self.split
                and type(m['parts']) is list and len(m['parts'])==2,'Two parts including an empty second part')
            sizes=[min(self.length,self.split),max(0,self.length-self.split)]
            whole=hashlib.sha256();logical_bytes=0
            for i,(p,spec,n) in enumerate(zip(m['parts'],parts_spec,sizes)):
                check();require(type(p) is dict and set(p)==set(spec)|{'bytes','sha256','token'}
                    and all(p[k]==v for k,v in spec.items())
                    and type(p['bytes']) is int and p['bytes']==n
                    and all(type(p[k]) is int for k in ('ordinal','offset','cap'))
                    and type(p['token']) is list and len(p['token'])==8
                    and all(type(v) is int for v in p['token']),'Canonical part fields and exact length')
                digest(p['sha256']);fd,before=open_exact(p['path'],p['cap']);self.fds.append(fd)
                self.part_tokens.append(before)
                require(before==p['token'] and before[5]==n,'Manifest identifies this physical original')
                h=hashlib.sha256();size=0
                while size<n:
                    check();raw=os.pread(fd,min(BLOCK,n-size),size)
                    require(raw,'No truncated segment');size+=len(raw);h.update(raw);whole.update(raw)
                require(os.pread(fd,1,size)==b'' and size==n and h.hexdigest()==p['sha256']
                    and before==token(os.fstat(fd))==token(Path(p['path']).stat()),
                    'Complete segment SHA/EOF including empty part')
                logical_bytes+=size
            require(logical_bytes==self.length and whole.hexdigest()==expected['sha256'],
                'Whole logical SHA in canonical order, not merely two separate hashes')
            self._budget(m['write_budget'],sizes,parts_spec);self.stable()
        except BaseException as primary:
            try:self.close(check_stable=False)
            except BaseException as closing:primary.add_note('Saved original descriptor close: '+repr(closing))
            raise

    def _budget(self,b,sizes,spec):
        require(type(b) is dict and set(b)=={'logical_cap','logical_high_water','logical_written_prefix',
            'part_caps','part_high_water','write_calls','requested_bytes_including_header_rewrites',
            'reservation_refunds','failed'} and b['failed'] is False
            and all(type(b[k]) is int and b[k]>=0 for k in ('logical_cap','logical_high_water',
                'logical_written_prefix','write_calls','requested_bytes_including_header_rewrites','reservation_refunds'))
            and b['logical_cap']==self.cap and b['logical_high_water']==self.length
            and b['logical_written_prefix']==self.length and b['reservation_refunds']==0
            and type(b['part_caps']) is list and type(b['part_high_water']) is list
            and len(b['part_caps'])==len(b['part_high_water'])==2
            and all(type(x) is int for x in b['part_caps']+b['part_high_water'])
            and b['part_caps']==[p['cap'] for p in spec] and b['part_high_water']==sizes
            and b['write_calls']>0 and b['requested_bytes_including_header_rewrites']>=self.length,
            'Complete nonrefunded high-water writes including final header patches')

    @property
    def name(self):return self.expected['path']
    def readable(self):return True
    def writable(self):return False
    def seekable(self):return True
    def fileno(self):raise OSError('No single descriptor for the logical archive')
    def tell(self):require(not self.closed,'Open saved stream');return self.pos
    def seek(self,offset,whence=os.SEEK_SET):
        self.check();require(not self.closed and type(offset) is int,'Integer saved logical seek')
        if whence==os.SEEK_SET:target=offset
        elif whence==os.SEEK_CUR:target=self.pos+offset
        elif whence==os.SEEK_END:target=self.length+offset
        else:raise ValueError('Saved logical seek origin')
        require(0<=target<=self.length,'Logical seek remains inside the complete stream')
        self.pos=target;return target
    def read(self,size=-1):
        self.check();require(not self.closed and type(size) is int and size>=-1,'Finite saved logical read')
        n=self.length-self.pos if size==-1 else min(size,self.length-self.pos)
        require(0<=n<=MAX_READ,'Bounded virtual read; no whole archive allocation')
        result=bytearray()
        while len(result)<n:
            self.check();i=0 if self.pos<self.split else 1
            at=self.pos if i==0 else self.pos-self.split
            remaining=self.manifest['parts'][i]['bytes']-at
            count=min(BLOCK,n-len(result),remaining)
            require(count>0,'Progress at virtual segment boundary')
            raw=os.pread(self.fds[i],count,at)
            require(len(raw)==count,'Complete saved segment read');result.extend(raw);self.pos+=count
        return bytes(result)
    def readinto(self,buffer):
        v=memoryview(buffer).cast('B');raw=self.read(len(v));v[:len(raw)]=raw;return len(raw)
    def stable(self):
        self.check();require(not self.closed,'Open originals for final identity check')
        require(self.manifest_token==token(os.fstat(self.manifest_fd))
            ==token(Path(self.expected['path']).stat()),'Manifest fd and path unchanged after consumption')
        for i,p in enumerate(self.manifest['parts']):
            self.check();require(self.part_tokens[i]==token(os.fstat(self.fds[i]))
                ==token(Path(p['path']).stat()),'Both segment descriptors and paths remain unchanged')
    def close(self,check_stable=True):
        if self.closed:return
        error=None
        try:
            if check_stable:self.stable()
        except BaseException as exc:error=exc
        finally:
            for fd in self.fds:
                try:os.close(fd)
                except OSError as exc:
                    if error is None:error=exc
            if self.manifest_fd is not None:
                try:os.close(self.manifest_fd)
                except OSError as exc:
                    if error is None:error=exc
            self.closed=True
        if error is not None:raise error
