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
                    match = re.search(r"(\d\d)-01-01-01-0([12])-0([12])-(\d\d)\.(csv|wav)$",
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
            check(self.requests<180 and self.budget+(stop-start)<48*1024**2)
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
        # Two public statements, same recorded condition and repetition, same person.
        repetition = 1+actor%2
        result = []
        for phrase in (1,2):
            idx = (actor,phrase,repetition)
            a = audio(self.member(0,idx))
            v = visual(self.member(1,idx))
            result.append((v,a))
        return result

    def receipt(self):
        return dict(ordered_member_digest=self.seal.hexdigest(),received_bytes=self.received,
                    requests=self.requests,requested_bytes=self.budget,transfer_errors=self.errors,
                    physical_archive_digests_verified=False,tail_and_member_checks=True)


def audio(raw):
    with wave.open(io.BytesIO(raw),"rb") as f:
        check(f.getnchannels()==1 and f.getsampwidth()==2 and f.getframerate()==48000)
        n = f.getnframes()
        q = np.frombuffer(f.readframes(n),"<i2").astype(float)
    check(len(q)==n and 48000<=n<=8*48000)
    return q**2


def visual(raw):
    reader = csv.reader(io.StringIO(raw.decode("utf-8-sig")))
    names = [k.strip().lower() for k in next(reader)]
    keys = ["confidence","x_48","y_48","x_54","y_54","x_62","y_62","x_66","y_66"]
    indexes = [names.index(k) for k in keys]
    z = np.array([[float(row[j]) for j in indexes] for row in reader if row])
    check(30<=len(z)<=300)
    span = np.hypot(z[:,1]-z[:,3],z[:,2]-z[:,4])
    opening = np.hypot(z[:,5]-z[:,7],z[:,6]-z[:,8])
    valid = (z[:,0]>=.8)&(span>1)&np.isfinite(z).all(1)
    check(valid.mean()>=.75)
    points = np.flatnonzero(valid)
    signal = np.interp(np.arange(len(z)),points,opening[valid]/span[valid])
    check(np.isfinite(signal).all())
    return signal


def bins(x,T=24,central=True):
    # Normalized time, independent of raw recording duration.
    lo,hi = ((.2,.8) if central else (0.,1.))
    edges = np.rint(np.linspace(lo,hi,T+1)*len(x)).astype(int)
    check(np.all(np.diff(edges)>0))
    return np.array([x[i:j].mean() for i,j in zip(edges,edges[1:])])
