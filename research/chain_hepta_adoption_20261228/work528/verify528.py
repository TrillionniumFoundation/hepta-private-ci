"""Compare the joined run against the two separately recorded stages."""
import base64,hashlib,json,zlib
from pathlib import Path

def need(ok):
    if not ok:raise ValueError('joined reference')

def main():
    root=Path(__file__).resolve().parent
    def file(k):return (root/k).read_bytes()
    def sha(x):return hashlib.sha256(x).hexdigest()
    def load(k):return json.loads(zlib.decompress(base64.b64decode(file(k).strip(),validate=True)))
    r=load('joined528.b64')
    baseline=load('../work524/native524.b64')
    observed=load('../work526/packets526.b64')
    pins=json.loads(file('../work524/owner524.json'))
    need(r['schema']=='P528-v1'and r['complete']and r['removed'] and r['phase']==8 and r['mode']=='integrated')
    need(r['program']==sha(file('integrated528.py')) and r['code']['transport528.py']==sha(file('transport528.py')))
    for k in ('codec497.py','choose525.py'):need(r['code'][k]==observed['code'][k])
    need(baseline['complete']and baseline['removed']and observed['complete']and observed['removed'])
    need(r['same_trajectory']and r['same_selected']and r['owner']==pins)
    for k in ('pre','observed','configuration','shape','prompt','controls','reference','versions','owner','bridge_sha','reads','retained'):
        need(baseline[k]==r[k])
    a,b=pins['versions']
    need(len(r['received_parts'])==len(set(r['received_parts']))==7)
    need(all(len(bytes.fromhex(h))==32 for h in r['received_parts']))
    old={x['cache']:x for x in observed['cases']if x['seed']==2963 and x['unit']==16384}
    cold,warm=r['transfers']
    for x,mode,n in [(cold,'cold',0),(warm,'full',1)]:
        need(x['cache']==mode and x['unit']==16384 and x['mask']==n)
        need(x['event']==dict(target=b['payload'],bytes=100352,chunks=7,refs=n))
        for k in ('cache','unit','encoded','wire','body','event','directory'):
            need(x[k]==old[mode][k])
        need(old[mode]['assignment'].replace('4','1')==x['assignment'])
        need(x['encoded']==x['single']==x['directory']+x['body'])
        need(x['old_bytes']==n*100352 and x['directory']==39+25*35+32*n)
    receipts=[]
    for i,v in enumerate(r['reads']):
        k=i%2
        p=pins['versions'][k]
        need(v['restored']['base.bin']==p['payload'] and p['wire']==v['wire_sha'])
        need(v['prediction']==pins['refs'][k]and v['output_bytes']==2097152)
        need(v['counts'][:3]==[6,12,103121] and v['version']==k+1)
        receipts.append([v['tag'],p['step'],v['wire'],*v['counts']])
    need(receipts[1][-3:]==[4,7,100352]and receipts[2][-3:]==[0,0,0])
    need(r['retained']==[pins['refs'][0]]*2)
    return dict(rows=receipts,old_bytes=warm['old_bytes'],target_state=b['payload'],
        cold_packet=cold['encoded'],warm_packet=warm['encoded'],bytes_saved=cold['encoded']-warm['encoded'],
        packet_digests=[x['wire']for x in (cold,warm)],output_comparisons=5,output_values=2621440,
        receipt_sha256=sha(file('joined528.b64').strip()))
if __name__=='__main__':print(json.dumps(main(),indent=2,sort_keys=True))
