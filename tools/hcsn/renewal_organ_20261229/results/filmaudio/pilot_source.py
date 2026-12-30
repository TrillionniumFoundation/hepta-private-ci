"""Owner-only public archive sampler. No model or score access."""
import struct,sys,os,hashlib,json,re,time,zlib,concurrent.futures
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from meta_range import section,need
from meta_project import TRAIN,DEV,TEST
LOCK='3c3ebe47ced2edd04e5633604cd0bfa1884c3af1ec980650d30891983de0c157'
FIRST={1:'train',2:'dev',3:'test'}
SPLITS={'train':TRAIN,'dev':DEV,'test':TEST}
COUNT=96
def sha(b):return hashlib.sha256(b).hexdigest()
def check():
    need(sha((HERE/'registration.json').read_bytes())==LOCK)
def cached(q,offset,n,account):
    need(0<n<=2_000_000)
    key=sha((q['id']+'/'+str(offset)+'/'+str(n)).encode())
    path=HERE/'sparse'/key
    if path.is_file():
        b=path.read_bytes();need(len(b)==n);return b
    for attempt in range(4):
        try:
            b=section(q,offset,n)
            need(b and len(b)==n)
            dest=path.with_suffix('.new')
            dest.write_bytes(b);dest.rename(path)
            account.append(n)
            return b
        except (ValueError,OSError,TimeoutError)as e:
            if getattr(e,'code',0)in(401,403,404):raise
            time.sleep(2**attempt)
    raise ValueError('public range unavailable')
def readspan(q,offset,n,account):
    need(0<=offset and offset+n<=q['size'] and 0<n<=18_000_000)
    return b''.join(cached(q,offset+i,min(2_000_000,n-i),account)for i in range(0,n,2_000_000))
def audio_prefix(q,split,upper,account):
    expanded=bytearray();mp3={};inflater=zlib.decompressobj(31)
    offset=0;idx=0
    pattern=rb'(?:.*/)?qa_'+split.encode()+rb'-([0-9]+)\.mp3'
    while offset<6_000_000 and len(mp3)<COUNT:
        piece=readspan(q,offset,2_000_000,account);offset+=len(piece)
        expanded.extend(inflater.decompress(piece,10_000_000))
        need(not inflater.unconsumed_tail and len(expanded)<=24_000_000)
        while idx+512<=len(expanded)and len(mp3)<COUNT:
            t=expanded[idx:idx+512]
            size=int(t[124:136].strip(b' \0'),8)
            need(0<=size<=4_000_000)
            if idx+512+size>len(expanded):break
            expect=int(t[148:156].strip(b' \0'),8)
            need(sum(t[:148])+8*32+sum(t[156:])==expect)
            name=bytes(t[:100]).split(b'\0')[0]
            m=re.fullmatch(pattern,name)
            if m and t[156]in (48,0):
                i=int(m[1]);need(0<=i<upper and i not in mp3 and size>0)
                mp3[i]=bytes(expanded[idx+512:idx+512+size])
            idx+=512+((size+511)//512)*512
    return mp3,offset
def central(q,split,upper,account):
    tail=readspan(q,q['size']-65536,65536,account)
    at=tail.rfind(b'PK\x05\x06');need(at>=0)
    n,size,start=struct.unpack_from('<HII',tail,at+10)
    if n==65535:
        j=tail.rfind(b'PK\x06\x06',0,at)
        need(j>=0)
        n,size,start=struct.unpack_from('<QQQ',tail,j+32)
    need(n==upper and size<=18_000_000)
    raw=readspan(q,start,size,account)
    idx=0;out={}
    while idx<size:
        need(raw[idx:idx+4]==b'PK\x01\x02')
        flags,codec=struct.unpack_from('<HH',raw,idx+8)
        crc,cz,sz,fn,ex,cm=struct.unpack_from('<IIIHHH',raw,idx+16)
        loc=struct.unpack_from('<I',raw,idx+42)[0]
        name=raw[idx+46:idx+46+fn]
        if loc==0xffffffff:
            # Only train files use this ZIP64 field. Their compressed and
            # uncompressed lengths remain ordinary 32-bit sizes.
            need(ex==12 and cz<0xffffffff and sz<0xffffffff)
            field,length,loc=struct.unpack_from('<HHQ',raw,idx+46+fn)
            need(field==1 and length==8)
        need(flags&9==0 and codec in (0,8)and 0<sz<=1_000_000 and 0<cz<=1_000_000)
        m=re.fullmatch(b'qa_'+split.encode()+rb'-([0-9]+)\.npy',name);need(m)
        i=int(m[1]);need(i not in out and 0<=loc<start)
        out[i]=(loc,cz,sz,crc,codec,name)
        idx+=46+fn+ex+cm
    need(idx==size and set(out)==set(range(n)))
    return out
def blocks(entries,ids):
    spans=[]
    for i in sorted(ids,key=lambda i:entries[i][0]):
        off,cz,sz,_,_,name=entries[i]
        end=off+30+len(name)+cz+64
        if spans and off-spans[-1][1]<=12000 and end-spans[-1][0]<=1_998_000:
            spans[-1][2].append(i);spans[-1][1]=end
        else:spans.append([off,end,[i]])
    return spans
def unpack(data,off,entry):
    loc,cz,sz,crc,codec,name=entry
    j=loc-off;need(data[j:j+4]==b'PK\x03\x04')
    fn,ex=struct.unpack_from('<HH',data,j+26)
    need(ex<=64 and data[j+30:j+30+fn]==name)
    pos=j+30+fn+ex
    value=data[pos:pos+cz];need(len(value)==cz)
    if codec==8:value=zlib.decompressobj(-15).decompress(value,sz+1)
    need(len(value)==sz and zlib.crc32(value)==crc and value[:6]==b'\x93NUMPY')
    return value
def sources():
    return [(h,s)for h in (1,2,3)for s in (('train','test','dev')if h==2 else('train','test'))]
def panel(h,s,files):
    account=[]
    n=SPLITS[s][h-1]
    selected=HERE/'panels'/f'{h}-{s}';selected.mkdir(exist_ok=True)
    if (selected/'ready.json').exists():
        return json.loads((selected/'ready.json').read_bytes())
    q=files[f'{h}-hop/audio/qa_{s}.npz']
    if FIRST[h]==s:mp3,prefix=audio_prefix(files[f'{h}-hop/audio/audio_mp3.tar.gz'],s,n,account)
    else:mp3={};prefix=0
    directory=central(q,s,n,account)
    ids=list(mp3)
    ids+=[j for j in sorted(directory,key=lambda i:directory[i][0])if j not in mp3][:COUNT-len(ids)]
    need(len(ids)==len(set(ids))==COUNT)
    table=selected/'indices.json'
    if table.is_file():need(json.loads(table.read_bytes())==ids)
    else:table.write_text(json.dumps(ids))
    for j,i in enumerate(ids):
        if i in mp3:(selected/f'{j}.mp3').write_bytes(mp3[i])
    parts=blocks(directory,ids)
    plan=dict(count=len(ids),mp3=len(mp3),prefix_bytes=prefix,ranges=len(parts),
              selected_npy_bytes=sum(directory[i][2]for i in ids))
    (selected/'schedule.json').write_text(json.dumps(plan))
    for j,(a,b,positions)in enumerate(parts):
        buf=readspan(q,a,b-a,account)
        for i in positions:
            npy=unpack(buf,a,directory[i])
            (selected/f'{ids.index(i)}.npy').write_bytes(npy)
    plan.update(newly_retrieved_bytes=sum(account))
    (selected/'ready.json').write_text(json.dumps(plan))
    return plan
def run(files):
    check()
    (HERE/'panels').mkdir(exist_ok=True);(HERE/'sparse').mkdir(exist_ok=True)
    def one(t):
        try:
            data=panel(*t,files)
            return [data['count'],data['mp3']]
        except Exception as e:
            import traceback
            return [type(e).__name__,[q.lineno for q in traceback.extract_tb(e.__traceback__) if Path(q.filename).name==Path(__file__).name]]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3)as ex:
        return list(ex.map(one,sources()))
if __name__=='__main__':
    os.umask(0o077)
    results=run(json.loads(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(results))
