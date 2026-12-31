"""Read limited official public record ranges in memory. No identifiers or samples written."""
import csv, hashlib, io, os, pathlib, re, struct, time, urllib.error
import urllib.request, urllib.parse, wave, zipfile, zlib
os.environ.update(OPENBLAS_NUM_THREADS="1",CUDA_VISIBLE_DEVICES="")
import numpy as np

ROWS = [
    (1188976,"Audio_Speech_Actors_01-24.zip",208468073,
     "d90fd5017b3f42d2234b22822afe3fad034b0b81b54742a68639240c15ca4d61"),
    (3255102,"FacialTracking_Actors_01-24.zip",417163019,
     "828ba1de6100ef0f18afc82e7c2b3f2e0ad0f9b706a8e1901ab76c7ab77a48e9"),
]


def check(x):
    if not x:
        raise ValueError("data contract")


def sha(b):
    return hashlib.sha256(b).hexdigest()


class SameHost(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        x = urllib.parse.urlparse(newurl)
        if x.scheme!="https" or x.netloc!="zenodo.org":
            raise PermissionError("external redirect")
        return super().redirect_request(req,fp,code,msg,headers,newurl)


class Data:
    def __init__(self):
        self.opener = urllib.request.build_opener(SameHost)
        self.requests = self.budget = self.received = self.errors = 0
        self.members = []
        self.seal = hashlib.sha256()
        self.last = 0.
        for k,(_,_,size,digest) in enumerate(ROWS):
            tail = self.read(k,size-524288,size)
            check(sha(tail)==digest)
            with zipfile.ZipFile(io.BytesIO(tail)) as archive:
                records = archive.infolist()
                check(len(records)==[1440,2452][k] or 1440<=len(records)<=2500)
                found = {}
                for info in records:
                    match = re.search(r"(\d\d)-01-05-01-0([12])-0([12])-(\d\d)\.(csv|wav)$",
                                      info.filename,re.I)
                    if not match:
                        continue
                    check(match[5].lower()==["wav","csv"][k])
                    idx = (int(match[4]),int(match[2]),int(match[3]))
                    check(idx not in found and info.compress_type in (0,8))
                    check(not info.flag_bits&1 and 0<info.file_size<=4*1024**2)
                    check(0<info.compress_size<=512*1024)
                    offset = size-len(tail)+info.header_offset
                    found[idx] = (offset,info)
                check(len(found)==96)
                self.members.append(found)

    def read(self,k,start,stop):
        record,name,total,_ = ROWS[k]
        check(0<=start<stop<=total and stop-start<=768*1024)
        suffix = "?download=1" if k==0 else ""
        url = "https://zenodo.org/records/%d/files/%s%s"%(record,name,suffix)
        for attempt in range(3):
            check(self.requests<220 and self.budget+(stop-start)<48*1024**2)
            delay = self.last+2.1-time.monotonic()
            if delay>0:
                time.sleep(delay)
            self.requests += 1
            self.budget += stop-start
            self.last = time.monotonic()
            headers = {"User-Agent":"AV-event public academic sample read",
                       "Accept-Encoding":"identity","Range":"bytes=%d-%d"%(start,stop-1)}
            req = urllib.request.Request(url,headers=headers)
            try:
                with self.opener.open(req,timeout=80) as f:
                    check(f.status==206)
                    check(f.getheader("Content-Range")=="bytes %d-%d/%d"%(start,stop-1,total))
                    b = f.read(stop-start+1)
                    check(len(b)==stop-start)
                    self.received += len(b)
                    return b
            except urllib.error.HTTPError as e:
                if e.code not in (500,502,503,504):
                    raise PermissionError("public source unavailable",e.code) from None
            except (TimeoutError,urllib.error.URLError,ConnectionError):
                pass
            self.errors += 1
        raise OSError("bounded transfer failed")

    def member(self,k,index):
        start,info = self.members[k][index]
        obj = self.read(k,start,start+info.compress_size+1024)
        check(obj[:4]==b"PK\3\4" and struct.unpack_from("<H",obj,8)[0]==info.compress_type)
        a,b = struct.unpack_from("<HH",obj,26)
        check(a+b+30<=1024 and obj[30:30+a].decode("ascii")==info.filename)
        buf = obj[30+a+b:30+a+b+info.compress_size]
        if info.compress_type==8:
            dec = zlib.decompressobj(-15)
            buf = dec.decompress(buf,4*1024**2+1)
            check(dec.eof and not dec.unused_data and not dec.unconsumed_tail)
        check(len(buf)==info.file_size and zlib.crc32(buf)==info.CRC)
        self.seal.update(hashlib.sha256(buf).digest())
        return buf

    def collect(self,actor):
        # Both repetitions of both statements. No original length is passed on.
        return [[self.segment((actor,phrase,rep)) for rep in (1,2)] for phrase in (1,2)]

    def segment(self,idx):
        sound=self.member(0,idx)
        face=self.member(1,idx)
        narrow=np.stack((visual(face)[1],audio(sound)[1]))
        wide=np.stack((mouth(face),voice(sound)),axis=1)
        check(narrow.shape==(2,24) and wide.shape==(2,2,44))
        return narrow,wide[0],wide[1]

    def receipt(self):
        return dict(ordered_member_digest=self.seal.hexdigest(),received_bytes=self.received,
                    requests=self.requests,requested_bytes=self.budget,transfer_errors=self.errors,
                    physical_archive_digests_verified=False,tail_and_member_checks=True)


# All bins are indexed relative to a fixed absolute start and stop.
START,WIDTH,N,RATE = 1.10,1.20,24,48000


def grid(warp,centers=False):
    u = (np.arange(N)+.5)/N if centers else np.arange(N+1)/N
    return u+.5*u*(1-u) if warp else u


def audio(raw):
    with wave.open(io.BytesIO(raw),"rb") as f:
        channels = f.getnchannels()
        check(channels in (1,2) and f.getsampwidth()==2 and f.getframerate()==RATE)
        f.setpos(round(RATE*START))
        count = round(RATE*WIDTH)
        x = np.frombuffer(f.readframes(count),"<i2").astype(np.int64)
    check(len(x)==count*channels)
    power = (x*x).reshape(count,channels).sum(axis=1)
    result = []
    for warp in (False,True):
        edge = np.rint(grid(warp)*count).astype(np.int64)
        check(edge[0]==0 and edge[-1]==count and np.all(np.diff(edge)>0))
        q = np.array([(power[l:r].sum()*256+(r-l)*channels//2)//((r-l)*channels)
                      for l,r in zip(edge,edge[1:])],np.int64)
        result.append(q)
    return result


def visual(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    names = [k.strip().lower() for k in next(reader)]
    keys = ["confidence","x_48","y_48","x_54","y_54","x_62","y_62","x_66","y_66"]
    indexes = [names.index(k) for k in keys]
    tick = names.index("timestamp")
    values = []
    for row in reader:
        if not row:
            continue
        t = float(row[tick])
        if START<=t<2.30:
            values.append([t]+[float(row[j]) for j in indexes])
    check(20<=len(values)<=80)
    z = np.array(values)
    t = z[:,0]
    check(np.all(np.diff(t)>0))
    span = np.hypot(z[:,2]-z[:,4],z[:,3]-z[:,5])
    opening = np.hypot(z[:,6]-z[:,8],z[:,7]-z[:,9])
    valid = (z[:,1]>=.8)&(span>1)&np.isfinite(z).all(1)
    check(valid.mean()>=.75)
    ts = t[valid]
    check(ts[0]<=START+.10 and ts[-1]>=START+WIDTH-.10)
    ratio = opening[valid]/span[valid]
    check(np.all((ratio>=0)&(ratio<16)))
    result = []
    for warp in (False,True):
        centers = START+WIDTH*grid(warp,True)
        signal = np.interp(centers,ts,ratio)
        result.append(np.rint(signal*(1<<20)).astype(np.int64))
    return result

# Endpoint calibration and power analysis are local to 44 contiguous 50 ms bins.
COUNT=44
S0=.50
S1=2.70
STEP=2400
def voice(raw):
    with wave.open(io.BytesIO(raw),"rb") as f:
        channels=f.getnchannels()
        check(channels in (1,2) and f.getsampwidth()==2 and f.getframerate()==RATE)
        f.setpos(round(S0*RATE))
        z=np.frombuffer(f.readframes(COUNT*STEP),"<i2")
    check(len(z)==COUNT*STEP*channels)
    x=z.astype(np.float64).reshape(COUNT,STEP,channels)
    h=np.hanning(STEP)[:,None]
    p=np.abs(np.fft.rfft(h*x,axis=1))**2
    hz=np.fft.rfftfreq(STEP,1/RATE)
    mid=p[:,(hz>=300)&(hz<2800)].sum((1,2))
    high=p[:,(hz>=2800)&(hz<8000)].sum((1,2))
    voiced=mid*mid/np.maximum(1.,mid+high)
    broad=(x*x).mean((1,2))
    a=np.rint(1024*voiced**.25).astype(np.int64)
    b=np.rint(65536*broad**.25).astype(np.int64)
    check(np.all((a>=0)&(b>=0)&(a<2**38)&(b<2**38)))
    return a,b

def mouth(raw):
    reader=csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    names=[k.strip().lower() for k in next(reader)]
    mark=(36,45,48,54,61,67,62,66,63,65)
    ids=[names.index(k) for j in mark for k in ("x_%d"%j,"y_%d"%j)]
    tick,conf=map(names.index,("timestamp","confidence"))
    rows=[]
    for row in reader:
        if row and S0<=float(row[tick])<S1:
            rows.append([float(row[tick]),float(row[conf])]+[float(row[j]) for j in ids])
    check(36<=len(rows)<=132)
    z=np.asarray(rows)
    t=z[:,0]
    check(np.all(np.diff(t)>0))
    d=z[:,2:].reshape(-1,5,2,2)
    eye,lip,left,center,right=np.linalg.norm(d[:,:,0]-d[:,:,1],axis=-1).T
    good=(z[:,1]>=.8)&(eye>1)&(lip>1)&np.isfinite(z).all(1)
    check(good.mean()>=.70)
    ts=t[good]
    check(ts[0]<=S0+.15 and ts[-1]>=S1-.15)
    main=(left[good]+2*center[good]+right[good])/(4*eye[good])
    broad=center[good]/lip[good]
    centers=S0+(np.arange(COUNT)+.5)*STEP/RATE
    def interp(row):
        check(np.all((row>=0)&(row<16)))
        return np.rint(np.interp(centers,ts,row)*(1<<20)).astype(np.int64)
    return interp(main),interp(broad)
