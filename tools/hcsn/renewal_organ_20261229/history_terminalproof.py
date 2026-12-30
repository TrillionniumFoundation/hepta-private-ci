"""Check Git identity, per-part hashes and concatenated SHA-256 in indexed archive order.
No extraction, pickle handling or imported model code.
"""
from pathlib import Path
import hashlib,argparse,json,struct

def check(ok):
    if not ok:raise ValueError('archive or arithmetic')

def fetch(ids,root,k):
    oid=ids[k];f=root/oid
    check(len(oid)==40 and set(oid)<=set('0123456789abcdef') and not f.is_symlink() and f.is_file() and f.stat().st_size<1000000)
    buf=f.read_bytes()
    check(hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()==oid)
    return buf

STREAM = {"R9175":{"words":[4105195675,3798758744,3109183036,2216833301,2552657046,2913377576,1682007720,2442854305],"bytes":212185395,"upto":885,"complete":"f4b0509be26c7558b9525e3c8422311598267496ada69d28644166a8919affa1"},"R9176":{"bytes":47868685,"upto":200,"words":[691945399,294823023,1253720666,2111693955,1250386860,424853506,211866206,3104203467],"complete":"293e3fb71192a46f4aba425a7ddde4834a8763ac1952c0020ca0d25eb90662cb"},"R9177":{"bytes":47790300,"upto":200,"words":[749826362,4063063777,2329709392,1464224340,1915202631,1681389916,3113741352,4279924611],"complete":"2cb1713af22d6ee18adc8b5057464a547227ac476437f95cb997ec28ff1a7783"}}
RANGES = [('R9175',5977,'terminal'),('R9176',7061,'time2600'),('R9177',7261,'time900')]

def run(ids,cache,receipt):
    check(len(ids)==1288==len(set(ids.values())))
    out={}
    for k,first,label in RANGES:
        m=json.loads(fetch(ids,cache,k))
        rec=STREAM[k]
        check(m['rung']==label and len(m['parts'])==rec['upto'])
        check(struct.pack('>8I',*rec['words']).hex()==rec['complete']==m['archive_sha256'])
        agg=hashlib.sha256()
        size=0
        for i,p in enumerate(m['parts']):
            item='P'+str(first+i)
            check(item in ids and p['path']=='archive.part%04d'%i)
            check(0<p['bytes']<=240000 and len(p['sha256'])==64)
            check(i+1==len(m['parts'])or p['bytes']==240000)
            size+=p['bytes']
            if not receipt:
                b=fetch(ids,cache,item)
                check(len(b)==p['bytes'] and hashlib.sha256(b).hexdigest()==p['sha256'])
                agg.update(b)
        check(size==m['archive_bytes']==rec['bytes'])
        if not receipt:check(agg.hexdigest()==rec['complete'])
        out[label]=dict(first=first,parts=len(m['parts']),bytes=size,archive_sha256=rec['complete'],
                        manifest_git_blob=ids[k],reported_native_files_unexamined=m['native_files'])
    return dict(mode='recorded_stream_only'if receipt else 'local_byte_replay',
                payload_parts=sum(x['parts']for x in out.values()),payload_bytes=sum(x['bytes']for x in out.values()),
                archives=out,extracted=False,model_or_metrics_reproduced=False)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('map',type=Path)
    p.add_argument('cache',type=Path)
    p.add_argument('--receipt',action='store_true',help='Check only the stored stream receipt against manifests and the map')
    a=p.parse_args()
    print(json.dumps(run(json.loads(a.map.read_text()),a.cache,a.receipt),sort_keys=True,indent=1))
