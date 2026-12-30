"""Read bounded MP3 frames and numeric feature records from anonymous public ranges.
No playback, classification, scoring, credentials or local audio exports."""
import sys,math,re,struct,os,json,concurrent.futures,zlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meta_range import section,need
def frames(data):
    # Verify at least two successive non-free Layer III frames, no decoder.
    found=[]
    for i in range(max(0,len(data)-4)):
        if data[i]!=255 or data[i+1]&224!=224:continue
        h=int.from_bytes(data[i:i+4],'big')
        v=(h>>19)&3;layer=(h>>17)&3;br=(h>>12)&15;freq=(h>>10)&3
        if v==1 or layer!=1 or not 0<br<15 or freq>=3:continue
        rate=(44100,48000,32000)[freq]//{3:1,2:2,0:4}[v]
        kbps=((0,32,40,48,56,64,80,96,112,128,160,192,224,256,320)if v==3 else
              (0,8,16,24,32,40,48,56,64,80,96,112,128,144,160))[br]
        j=i+(144000 if v==3 else 72000)*kbps//rate+((h>>9)&1)
        if j+4>len(data):continue
        nexthead=int.from_bytes(data[j:j+4],'big')
        if h&0xfffe0c00==nexthead&0xfffe0c00:
            return rate
    return None
def check_mp3(q):
    raw=section(q,0,262144);need(raw)
    part=zlib.decompressobj(31).decompress(raw,2097152)
    idx=n=good=0
    while idx+512<=len(part):
        t=part[idx:idx+512]
        size=int(t[124:136].strip(b' \0'),8)
        if idx+512+size>len(part):break
        if t[:100].split(b'\x00')[0].endswith(b'.mp3') and size:
            n+=1
            rate=frames(part[idx+512:idx+512+size]);good+=int(rate is not None)
        idx+=512+((size+511)//512)*512
    return dict(archive='tar.gz',complete_prefix_members=n,layer3_sync=good)
def check_npz(q):
    raw=section(q,0,262144);need(raw)
    idx=n=good=0
    while idx+30<len(raw)and raw[idx:idx+4]==b'PK\x03\x04':
        h=struct.unpack_from('<HHHHHIIIHH',raw,idx+4)
        ver,flags,codec,_,_,crc,csz,sz,fn,extra=h
        need(codec in (0,8)and flags&9==0)
        i=idx+30+fn;j=i+extra
        if csz==0xffffffff or sz==0xffffffff:
            need(extra>=20 and raw[i:i+2]==b'\x01\x00')
            sz,csz=struct.unpack_from('<QQ',raw,i+4)
        need(sz<16*1024*1024 and csz>0)
        idx=j+csz
        if idx>len(raw):break
        n+=1
        value=raw[j:idx]
        if codec==8:value=zlib.decompressobj(-15).decompress(value,sz+1)
        need(len(value)==sz and zlib.crc32(value)==crc and value[:6]==b'\x93NUMPY')
        major=value[6];s=10 if major==1 else 12
        headerlen=int.from_bytes(value[8:s],'little');need(0<headerlen<3000)
        header=value[s:s+headerlen]
        dtype=re.search(rb"'descr'\s*:\s*'([<>])f([48])'",header)
        shape=re.search(rb"'shape'\s*:\s*\(\s*(\d+)\s*,\s*(\d+)\s*,?\s*\)",header)
        if dtype and shape:
            unit=int(dtype[2]);nr,nc=int(shape[1]),int(shape[2])
            v=value[s+headerlen:]
            fmt=dtype[1].decode()+('d'if unit==8 else'f')
            need(0<nr*nc*unit==len(v))
            floats=[x for x, in struct.iter_unpack(fmt,v)]
            good+=int(all(map(math.isfinite,floats))and min(floats)<max(floats))
    return dict(archive='npz',complete_prefix_members=n,finite_nonconstant_matrices=good)
def check_one(item):
    k,q=item
    try:
        outcome=check_mp3(q)if k.endswith('.tar.gz')else check_npz(q)
    except Exception as exc:outcome={'error':type(exc).__name__}
    return [k,outcome]
def check(records):
    with concurrent.futures.ThreadPoolExecutor(max_workers=2)as e:
        return dict(e.map(check_one,[(k,v)for k,v in sorted(records.items())if k.endswith(('.tar.gz','.npz'))]))
