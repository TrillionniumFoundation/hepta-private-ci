"""Synthetic rolling 1 GiB transfer. Python 3.9+, one CPU process, bounded disk."""
import base64,hashlib,json,os,platform,resource,sys,tempfile,time,zlib
M=1<<20
TOTAL=1024*M
WINDOW=32*M
CELL=64<<10
def raw(i):
    # Distinct 64 KiB cells with reproducible identifiers, never real weights.
    return hashlib.shake_256(b'cell422/'+i.to_bytes(8,'big')).digest(CELL)
def sha(x):return hashlib.sha256(x).digest()
def xor(a,b):
    if len(a)!=len(b):raise ValueError('width')
    return (int.from_bytes(a,'little') ^ int.from_bytes(b,'little')).to_bytes(len(a),'little')
def check(c):
    if not c:raise ValueError('invariant')
def clock():return time.perf_counter_ns()
def run(width):
    produced=hashlib.sha256()
    consumed=hashlib.sha256()
    directory=hashlib.sha256()
    serial=0
    lanes=[0,0,0]
    seconds=[]
    q=WINDOW//width
    recovery=[0,0,0]
    for origin in range(0,TOTAL,WINDOW):
        start=clock()
        source=b''.join(raw(i) for i in range(origin//CELL,(origin+WINDOW)//CELL))
        produced.update(source)
        ready=clock()
        with tempfile.TemporaryFile() as a,tempfile.TemporaryFile() as b,tempfile.TemporaryFile() as c:
            files=[a,b,c]
            slots=[]
            for i in range(0,WINDOW,width):
                left=source[i:i+width//2]
                right=source[i+width//2:i+width]
                share=(left,right,xor(left,right))
                ids=tuple(sha(s) for s in share)
                for f,s,h in zip(files,share,ids):
                    check(f.write(s)==width//2)
                    directory.update(h)
                slots.append(ids)
            for f in files:
                f.flush()
                check(f.tell()==WINDOW//2)
                f.seek(0)
            encoded=clock()
            # Receiver sees the per-window directory and two files per stripe.
            del source,share,left,right
            for j,ids in enumerate(slots):
                missing=serial%3
                parts=[None,None,None]
                got=[]
                for role,f in enumerate(files):
                    if role==missing:continue
                    f.seek(j*(width//2))
                    v=f.read(width//2)
                    check(len(v)==width//2 and sha(v)==ids[role])
                    lanes[role]+=len(v)
                    parts[role]=v
                    got.append(v)
                parts[missing]=xor(*got)
                check(sha(parts[missing])==ids[missing])
                consumed.update(parts[0])
                consumed.update(parts[1])
                recovery[missing]+=1
                serial+=1
            decoded=clock()
        end=clock()
        seconds.append([ready-start,encoded-ready,decoded-encoded,end-decoded])
        check(len(slots)==q)
    check(produced.digest()==consumed.digest() and serial*width==sum(lanes)==TOTAL)
    return dict(width=width,original=produced.hexdigest(),received=consumed.hexdigest(),
        ordered_share_ids=directory.hexdigest(),stripes=serial,share_digests=3*serial,
        directory_payload=96*serial,role_read_bytes=lanes,recovered=recovery,
        all_stored_payload=3*TOTAL//2,window_count=len(seconds),nanoseconds=seconds,
        high_water_linux_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
def sweep():
    check(sys.platform=='linux' and TOTAL%WINDOW==0)
    runs=[run(n)for n in [1*M,4*M,256<<10,1*M]]
    check(len({r['received'] for r in runs})==1 and runs[0]['ordered_share_ids']==runs[-1]['ordered_share_ids'])
    return dict(python=platform.python_version(),size=TOTAL,cell=CELL,window=WINDOW,runs=runs)
if __name__=='__main__':
    b=json.dumps(sweep(),sort_keys=True,separators=(',',':')).encode()
    with open('stream422.b64','xb')as out:out.write(base64.b64encode(zlib.compress(b,9)))
