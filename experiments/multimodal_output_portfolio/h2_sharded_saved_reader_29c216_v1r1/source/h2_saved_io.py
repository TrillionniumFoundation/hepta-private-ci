"""Bounded saved-data I/O and lossless small projections; no candidate import."""
from pathlib import Path, PurePosixPath
from fractions import Fraction
import hashlib, json, os, stat, struct, zipfile
from reader_io import require, pin, encoded, decode, exact, tool_object
import h2_saved_contract as C


def relative(name):
    require(type(name) is str and name != '' and '\\' not in name, 'canonical relative name')
    p = PurePosixPath(name)
    require(not p.is_absolute() and str(p) == name and all(x not in ('','..','.') for x in p.parts),
            'bounded relative member')
    return name


def sync_dir(path):
    fd = os.open(path, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try: os.fsync(fd)
    finally: os.close(fd)


def exclusive_dir(path):
    path = Path(path)
    require(path.is_absolute() and path.parent.is_dir() and not path.parent.is_symlink(), 'existing owned parent')
    path.mkdir(mode=0o700); sync_dir(path); sync_dir(path.parent)
    return path


def stat_word(path):
    s = Path(path).lstat()
    require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1, 'single-link regular saved file')
    return [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]


def read(path, maximum=C.FILE_CAP, expected=None):
    path = Path(path)
    require(path.is_absolute(), 'absolute saved original')
    fd = os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        s = os.fstat(fd); before = [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns]
        require(stat.S_ISREG(s.st_mode) and s.st_nlink == 1 and 0 <= s.st_size <= maximum, 'bounded saved file')
        chunks=[]; count=0
        while True:
            part=os.read(fd,min(1<<20,maximum+1-count))
            if not part: break
            chunks.append(part); count+=len(part)
            require(count<=maximum,'saved file byte ceiling')
        e=os.fstat(fd)
        require(before==[e.st_dev,e.st_ino,e.st_size,e.st_mtime_ns,e.st_ctime_ns]
                and count==s.st_size and stat_word(path)==before,'stable complete saved EOF')
    finally: os.close(fd)
    raw=b''.join(chunks)
    if expected is not None: require(exact(pin(raw),{k:expected[k] for k in ('bytes','sha256')}),'saved full SHA/bytes')
    return raw


def read_json(path, maximum=C.FILE_CAP, expected=None):
    return decode(read(path,maximum,expected),maximum)


def write(path, raw, maximum=C.OUTPUT_CAP):
    require(type(raw) is bytes and len(raw)<=maximum,'bounded new original bytes')
    path=Path(path)
    with path.open('xb') as f:
        f.write(raw);f.flush();os.fsync(f.fileno())
    sync_dir(path.parent)
    require(read(path,maximum)==raw,'new original full readback')
    return {'path':str(path),**pin(raw)}


def write_json(path, value, maximum=C.OUTPUT_CAP): return write(path,encoded(value),maximum)


def source_inventory(root, expected_sha):
    root=Path(root).resolve(strict=True); raw=read(root/'SOURCE_MANIFEST.json',C.SOURCE_CAP)
    require(pin(raw)['sha256']==expected_sha,'frozen complete source manifest')
    mf=decode(raw,C.SOURCE_CAP); files=mf['files']
    require(type(files) is dict and 0<len(files)<=512,'finite source file map')
    total=len(raw)
    for name,p in sorted(files.items()):
        relative(name); data=read(root/name,C.SOURCE_CAP,p);total+=len(data)
        require(total<=C.SOURCE_CAP,'full source bound')
    actual={p.relative_to(root).as_posix() for p in (root/'source').rglob('*.py')}
    require(actual=={n for n in files if n.startswith('source/') and n.endswith('.py')},
            'no extra or missing active saved-reader source')
    return {'manifest_sha256':expected_sha,'files':files,'members':len(files),'bytes':total}


def pack(value, depth=0):
    """All scalar bits and small array words; no model classes reconstructed."""
    require(depth<=128,'small saved projection depth')
    t=type(value)
    if value is None or t in (bool,int,str): return value
    if t is float:return {'@':'f64','hex':struct.pack('<d',value).hex()}
    if t is Fraction:return {'@':'fraction','n':str(value.numerator),'d':str(value.denominator)}
    if t is bytes:return {'@':'bytes','hex':value.hex()}
    if t in (list,tuple):return {'@':t.__name__,'items':[pack(x,depth+1) for x in value]}
    if t is dict:return {'@':'dict','items':[[pack(k,depth+1),pack(v,depth+1)] for k,v in value.items()]}
    import numpy as np
    if t is np.ndarray:
        require(not value.dtype.hasobject and value.dtype.fields is None and value.dtype.metadata is None,
                'plain small saved array')
        order='F' if value.flags.f_contiguous and not value.flags.c_contiguous else 'C'
        raw=value.tobytes(order=order)
        require(len(raw)<=2<<20,'small selected original array bound')
        return {'@':'array','dtype':value.dtype.str,'shape':list(value.shape),'order':order,'hex':raw.hex()}
    if isinstance(value,np.generic):return {'@':'numpy_scalar','dtype':value.dtype.str,'hex':value.tobytes().hex()}
    raise TypeError('Only inert saved projection types')


def unpack(value, depth=0):
    require(depth<=128,'small projection restore depth')
    if value is None or type(value) in (bool,int,str):return value
    require(type(value) is dict and type(value.get('@')) is str,'explicit saved type tag')
    tag=value['@']
    if tag=='f64':
        raw=bytes.fromhex(value['hex']);require(len(raw)==8,'saved F64 width');return struct.unpack('<d',raw)[0]
    if tag=='fraction':
        f=Fraction(int(value['n']),int(value['d']))
        require([str(f.numerator),str(f.denominator)]==[value['n'],value['d']],'saved canonical Fraction');return f
    if tag=='bytes':return bytes.fromhex(value['hex'])
    if tag in ('list','tuple'):
        items=[unpack(x,depth+1) for x in value['items']];return tuple(items) if tag=='tuple' else items
    if tag=='dict':
        out={}
        for k,v in value['items']:
            k=unpack(k,depth+1);require(k not in out,'unique saved mapping key');out[k]=unpack(v,depth+1)
        return out
    import numpy as np
    dtype=np.dtype(value['dtype']);raw=bytes.fromhex(value['hex'])
    require(not dtype.hasobject and dtype.fields is None and dtype.metadata is None and len(raw)<=2<<20,
            'plain bounded saved NumPy words')
    if tag=='numpy_scalar':
        require(len(raw)==dtype.itemsize,'saved scalar width');return np.frombuffer(raw,dtype=dtype)[0]
    require(tag=='array' and value['order'] in ('C','F'),'saved original array order')
    a=np.frombuffer(raw,dtype=dtype).reshape(value['shape'],order=value['order'])
    require(not a.flags.writeable,'immutable saved array');return a


class Journal:
    """Ordinary 128-line/1MiB blocks; inventory explicitly uses 4096-line/1MiB.

    The final receipt requires full fsync, directory sync and full SHA/EOF.
    A buffered row is never advertised as an individually durable ACK.
    """
    def __init__(self,path,checkpoint,reserve=lambda n:None,*,block_lines=128,block_bytes=1<<20):
        require((block_lines,block_bytes) in ((128,1<<20),
                (C.INVENTORY_BLOCK_LINES,C.INVENTORY_BLOCK_BYTES)), 'two fixed journal batching policies only')
        self.path=Path(path);self.f=self.path.open('xb');self.checkpoint=checkpoint
        self.reserve=reserve
        self.count=self.bytes=self.pending_bytes=self.pending_lines=0;self.closed=False
        self.block_lines=block_lines;self.block_bytes=block_bytes
        self.flush_calls=0;self.durable_records=0;self.closed_pin=None
        self.f.flush();os.fsync(self.f.fileno());sync_dir(self.path.parent)
    def put(self,value):
        self.checkpoint();require(not self.closed,'open complete reader journal');raw=encoded(value)
        require(len(raw)<=C.ROW_CAP and self.bytes+len(raw)<=C.LOG_CAP,'bounded complete reader journal')
        self.reserve(len(raw))
        self.f.write(raw);self.count+=1;self.bytes+=len(raw);self.pending_bytes+=len(raw);self.pending_lines+=1
        if self.pending_lines>=self.block_lines or self.pending_bytes>=self.block_bytes:self.flush()
    def flush(self):
        self.checkpoint();self.f.flush();os.fsync(self.f.fileno())
        self.flush_calls+=1;self.durable_records=self.count;self.pending_lines=self.pending_bytes=0
    def close(self):
        self.checkpoint()
        if self.closed_pin is not None:return dict(self.closed_pin)
        if not self.closed:
            self.flush();self.f.close();sync_dir(self.path.parent);self.closed=True
        result={'path':str(self.path),**stream_pin(self.path,C.LOG_CAP,self.checkpoint),'records':self.count,
            'block_lines':self.block_lines,'block_bytes':self.block_bytes,
            'fsync_blocks_after_creation':self.flush_calls,'durable_records':self.durable_records}
        require(result['bytes']==self.bytes and self.durable_records==self.count,
                'entire written journal durable and read back, not a pending group ACK')
        self.closed_pin=result
        return dict(result)


def stream_pin(path,cap,checkpoint=lambda:None):
    before=stat_word(path);require(before[2]<=cap,'bounded stream file');h=hashlib.sha256();n=0
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_CLOEXEC)
    try:
        while True:
            checkpoint();raw=os.read(fd,1<<20)
            if not raw:break
            n+=len(raw);require(n<=cap,'stream cap');h.update(raw)
    finally:os.close(fd)
    require(stat_word(path)==before and n==before[2],'unchanged stream EOF')
    return {'bytes':n,'sha256':h.hexdigest()}


def lines(path,expected=None,cap=C.LOG_CAP):
    if expected is not None:require(exact(stream_pin(path,cap),{k:expected[k] for k in ('bytes','sha256')}),'full journal identity')
    n=0
    with Path(path).open('rb') as f:
        while True:
            raw=f.readline(C.ROW_CAP+1)
            if not raw:break
            n+=len(raw);require(n<=cap and len(raw)<=C.ROW_CAP and raw.endswith(b'\n'),'complete bounded JSONL frame')
            yield decode(raw,C.ROW_CAP)


def small_archive(root,destination,checkpoint):
    """Archives only this reader stage, never the large original math tree."""
    root=Path(root);inventory={};total=0
    paths=sorted(root.iterdir());require(len(paths)<=65536,'bounded owned report file count')
    for path in paths:
        checkpoint();require(path.is_file() and not path.is_symlink(),'flat owned reader output')
        p=stream_pin(path,C.OUTPUT_CAP,checkpoint);total+=p['bytes'];require(total<=C.OUTPUT_CAP,'reader output sum cap')
        inventory[path.name]=p
    with Path(destination).open('xb') as output:
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_STORED,allowZip64=True) as z:
            for name,p in inventory.items():
                checkpoint();h=hashlib.sha256();n=0
                info=zipfile.ZipInfo(name,date_time=(2026,1,1,0,0,0));info.compress_type=zipfile.ZIP_STORED
                with (root/name).open('rb') as src,z.open(info,'w') as dst:
                    for block in iter(lambda:src.read(1<<20),b''):
                        checkpoint();dst.write(block);h.update(block);n+=len(block)
                require(exact({'bytes':n,'sha256':h.hexdigest()},p),'unchanged reader archive input')
                require(output.tell()<=C.ZIP_CAP,'small archive cap')
        output.flush();os.fsync(output.fileno())
    sync_dir(Path(destination).parent)
    with zipfile.ZipFile(destination) as z:
        require(z.namelist()==list(inventory),'whole ordered reader archive inventory')
        for name,p in inventory.items():
            h=hashlib.sha256();n=0
            with z.open(name) as f:
                for block in iter(lambda:f.read(1<<20),b''):
                    checkpoint();n+=len(block);h.update(block)
            require(exact({'bytes':n,'sha256':h.hexdigest()},p),'complete reader member SHA/CRC/EOF')
    return {'archive':{'path':str(destination),**stream_pin(destination,C.ZIP_CAP,checkpoint)},'members':inventory}
