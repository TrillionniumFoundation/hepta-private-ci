"""Read only 312 named image members via the upstream DAVIS range interface."""
import argparse,hashlib,json,struct,time,zlib
import concurrent.futures
from pathlib import Path
from urllib.request import Request,urlopen

URL='https://cgl.ethz.ch/Downloads/Data/Davis/DAVIS-data.zip'
TAG='"74b4f757-585a1da143ce4"'
SIZE=1958016855
INVENTORY='1ea68648bd1f40e9c75bb28ed34aaf5d14984c7e251722c0620d74b29e9a4838'
V1='53bfcd9fa15af2696905c6919f16558337929edc73250df78a078c813327892f'
NAMES='blackswan bmx-trees car-roundabout car-shadow cows dance-twirl dog horsejump-high kite-surf libby paragliding-launch scooter-black soapbox'.split()
ROOT=Path(__file__).resolve().parent


def sha(raw):return hashlib.sha256(raw).hexdigest()


def require(t,msg):
    if not t:raise ValueError(msg)


def canonical(d):return (json.dumps(d,sort_keys=True,allow_nan=False,indent=2)+'\n').encode()


def selection(index,plan):
    raw=Path(index).read_bytes()
    require(sha(raw)==INVENTORY,'upstream central directory')
    directory={r['name']:r for r in json.loads(raw)}
    old=Path(plan).read_bytes()
    require(len(directory)==14038 and sha(old)==V1,'upstream exclusions')
    v=json.loads(old)
    require(v['url']==URL and v['etag']==TAG and v['object_bytes']==SIZE,'pinned object')
    remain=set(v['publisher_splits']['val.txt']['captures'])-set(v['excluded_third_party_captures'])-set(v['captures'])
    require(sorted(remain)==NAMES and len(NAMES)==13,'fixed roster')
    entries=[directory['DAVIS/JPEGImages/480p/%s/%05d.jpg'%(s,i)] for s in NAMES for i in range(24)]
    require(len(entries)==312 and sum(r['compressed_bytes'] for r in entries)==37895030,'source size')
    return entries


def check_jpeg(raw,row):
    require(len(raw)==row['uncompressed_bytes'] and zlib.crc32(raw)==row['crc32'],'crc')
    require(raw[:2]==b'\xff\xd8' and raw[-2:]==b'\xff\xd9','jpeg')
    return raw


def obtain(row):
    start=row['local_header_offset']
    name=row['name'].encode('ascii')
    count=30+len(name)+64+row['compressed_bytes']
    require(0<start<SIZE and 0<count<2**20 and start+count<=SIZE,'range')
    span='%d-%d'%(start,start+count-1)
    req=Request(URL,headers={'Range':'bytes='+span,'If-Range':TAG,'Accept-Encoding':'identity'})
    with urlopen(req,timeout=35) as r:
        require(r.status==206 and r.headers.get('ETag')==TAG,'unconfirmed version')
        require(r.headers.get('Content-Range')=='bytes '+span+'/'+str(SIZE),'unexpected range')
        b=r.read(count+1)
    require(len(b)==count,'short transport')
    magic,_,flags,mode,_,_,crc,cs,us,n,z=struct.unpack_from('<4s5H3I2H',b)
    require(magic==b'PK\x03\x04' and flags==0 and mode in (0,8) and z<=64,'header')
    require((flags,mode,crc,cs,us)==tuple(row[k] for k in ('flags','compression_method','crc32','compressed_bytes','uncompressed_bytes')),'metadata')
    require(n==len(name) and b[30:30+n]==name,'member')
    packed=b[30+n+z:30+n+z+cs]
    if mode:
        dec=zlib.decompressobj(-15)
        jpg=dec.decompress(packed,us+1)
        require(dec.eof and not dec.unused_data and not dec.unconsumed_tail,'inflation length')
    else:jpg=packed
    return check_jpeg(jpg,row)


def file_name(row):
    return Path(row['name']).parent.name+'_'+Path(row['name']).name


def collect(entries,target):
    require(ROOT not in target.resolve().parents and ROOT!=target.resolve(),'private storage outside source')
    target.mkdir(mode=0o700,parents=True,exist_ok=True)
    require(not target.is_symlink(),'target type')
    def one(row):
        f=target/file_name(row)
        require(not f.is_symlink(),'source type')
        if not f.exists():
            try:raw=obtain(row)
            except Exception as e:return None,type(e).__name__
            with f.open('xb') as out:out.write(raw)
        return sha(check_jpeg(f.read_bytes(),row)),None
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results=[]
        for i,p in enumerate(pool.map(one,entries),1):
            results.append(p)
            if i%24==0:print(i,sum(t[0] is None for t in results),flush=True)
    from collections import Counter
    print('failures',dict(Counter(e for d,e in results if e)))
    require(all(d for d,e in results),'partial selection; retry same folder without substituting captures')
    return sha(canonical([d for d,e in results]))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('inventory',type=Path)
    cli.add_argument('v1',type=Path)
    cli.add_argument('--private',type=Path)
    args=cli.parse_args()
    plan=selection(args.inventory,args.v1)
    print(len(plan),sha(canonical(plan)),flush=True)
    if args.private:print('ordered hashes',collect(plan,args.private))
