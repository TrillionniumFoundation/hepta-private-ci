"""Extract only the delivery lengths, selection metadata and source counts from a fixed receipt."""
from pathlib import Path
import base64,hashlib,json,struct,zlib

ROOT=Path(__file__).resolve().parent.parent
PIN='b6674e87cb4eac0f459adcbf915c6b9a8a26177fc38c81094bdf0d832e85fb7b'
def sha(b): return hashlib.sha256(b).hexdigest()
def check(ok):
    if not ok: raise ValueError('source receipt mismatch')
def main():
    path=next(ROOT/n/'delta497.b64' for n in ['work497','recap497'] if (ROOT/n/'delta497.b64').is_file())
    b=path.read_bytes()
    check(sha(b)==PIN)
    r=json.loads(zlib.decompress(base64.b64decode(b.strip(),validate=True)))
    check(r['schema']=='P497-v1' and r['complete'] and r['removed'] and r['same_trajectory'])
    check(r['program']=='76533f33d79ab0e71e8eb2b444ffe75220d4a8f1e32f3ed5bebd67f83a90d0a0')
    check(r['plan']=='7224c6784002e5d196888e691c11920fc36292bfe4e98dbdeddb82536acf90b7')
    check(r['base']=='3f08c678fb8f0ef7380418f8dd1359d5feea292bf750fcd44c3607c25a98ced2')
    check(r['codec']=='50ed701d87fced66b15afdf7ddd343bd7d174465d7a17fc9c4c82adfc7b4e9dc')
    before=(ROOT/'work496/roles496.json').read_bytes()
    check(sha(before)=='d6e19b70c53b7413197d067518a1cf8c2ec784b54f4fbc215502fb7708266d4e')
    layout=json.loads(before)
    a,d=[v['manifest'] for v in r['versions']]
    data=bytes.fromhex(r['trial']['side_hex'])
    check(len(data)==943 and data[:4]==b'D497' and data[4:36].hex()==a['tensor_sha'] and data[36:68].hex()==d['tensor_sha'])
    lengths=r['trial']['lengths']
    records=list(struct.iter_unpack('>BH32s',data[68:]))
    check(len(lengths)==len(records)==25 and all(len(z)==5 and min(z)>0 for z in lengths))
    check([x[0] for x in lengths]==layout['sizes'])
    for v,(k,n,_) in zip(lengths,records):
        check((n,k)==min((x,i) for i,x in enumerate(v)))
    check([dict(version=x['version'],route=x['route']) for x in r['reads']]==layout['reads'])
    providers=[]
    for j,s in enumerate(r['stores']):
        check(s['role']==j and s['status']==0)
        ids=[i for i,m in enumerate(layout['masks']) if m>>j & 1]
        stock=[bytes.fromhex(a['chunks'][i]) for i in ids]+[records[i][2] for i in ids]
        check(s['inventory']==sha(b''.join(stock)))
        providers.append([s[q] for q in ('get','fetched_B','put','stored_B','sent_to_store_B','reply_B')])
    out=dict(receipt=PIN,program=r['program'],roles_pin=sha(before),sizes=lengths,
             survivor_masks=[m>>1 for m in layout['masks']],side_B=len(data),
             side_choices=[list(x[:2]) for x in records],routes=[x['route'] for x in r['reads']],
             provider_counts=providers)
    print(json.dumps(out,separators=(',',':'),sort_keys=True))
if __name__=='__main__': main()
