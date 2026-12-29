"""Audit the recorded measurements, lengths, independent placement arithmetic and common identities."""
from pathlib import Path
import hashlib,json,zlib,base64,sys
R=Path(__file__).resolve().parent
def ck(ok,name):
    if not ok:raise ValueError(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def profile(raw):
    data=json.loads(zlib.decompress(base64.b64decode(raw,validate=True)))
    m=1<<20
    size,window,cell=1024*m,32*m,m//16
    ck((data['size'],data['window'],data['cell'])==(size,window,cell),'shape')
    records=data['runs']
    ck([r['width']for r in records]==[m,4*m,m//4,m],'order')
    ck(len({q[k] for q in records for k in ['received','original']})==1,'whole identity')
    ck(records[0]['ordered_share_ids']==records[-1]['ordered_share_ids'],'repeated control')
    out=[]
    for r in records:
        w=r['width']
        n=size//w
        missing=[n//3+int(n%3>i) for i in range(3)]
        ck(n==r['stripes'] and r['recovered']==missing and r['role_read_bytes']==[(n-k)*w//2 for k in missing],'placements')
        ck(r['all_stored_payload']==size*3//2 and r['directory_payload']==n*96 and r['share_digests']==3*n,'bytes')
        rows=r['nanoseconds']
        ck(len(rows)==r['window_count']==size//window and all(len(t)==4 and all(type(j)==int and j>0 for j in t)for t in rows),'windows')
        stages=[sum(a) for a in zip(*rows)]
        out.append(dict(stripe_KiB=w//1024,directory_digest_KiB=n*96//1024,aligned_64KiB_amplification=w//cell,
            role_read_bytes=r['role_read_bytes'],stage_ns=stages,ordered_share_ids=r['ordered_share_ids'],
            generation_MiB_s=round(1024e9/stages[0],3),
            encode_MiB_s=round(1024e9/stages[1],3),receive_MiB_s=round(1024e9/stages[2],3),
            end_to_end_MiB_s=round(1024e9/sum(stages),3),rss_high_water_KiB=r['high_water_linux_KiB']))
    return dict(file=sha(raw),python=data['python'],original=records[0]['original'],rows=out)
def equivalent(a,b):
    def identities(x):return (x['original'],[(r['stripe_KiB'],r['ordered_share_ids'],r['role_read_bytes'])for r in x['rows']])
    ck(identities(a)==identities(b),'cross-runtime')
def main():
    src=sha((R.parent/'work422/stream422.py').read_bytes())
    ck(src=='79dc6b8d0c06f5212f1e25191905b2757f76c06733f37c2593b2fc21190b50d3','registered')
    local=profile((R/'local422.b64').read_bytes())
    out=dict(source=src,local=local)
    if (R/'cloud422.b64').exists():
        blob=(R/'cloud422.b64').read_bytes()
        meta=json.loads((R/'route422.json').read_bytes())
        ck(meta['script_sha256']==src,'source')
        phases=meta['phases']
        ck([x['state']for x in phases]==['PLANNED','REMOTE_TERMINAL','COLLECTED','COLLECTED'],'remote')
        ck({x['provider']for x in phases}=={'colab'} and len({x['digest']for x in phases})==1,'route')
        for x in phases[1:]:
            ck(x['success'] and x['artifact']==dict(sha256=sha(blob),size=len(blob)),'artifact')
        out['colab']=profile(blob)
        equivalent(local,out['colab'])
    if len(sys.argv)>1:equivalent(local,profile(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=='__main__':main()
