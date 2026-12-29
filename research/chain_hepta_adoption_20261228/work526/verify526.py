"""Offline comparison against stored HCSN checkpoints and independently enumerated plans."""
from pathlib import Path
from collections import defaultdict
import base64,json,zlib,hashlib
def need(x):
    if not x:raise ValueError("packet evidence")
def main():
    p=Path(__file__).resolve().parent
    def b(k):return (p/k).read_bytes()
    def receipt(k):return json.loads(zlib.decompress(base64.b64decode(b(k).strip(),validate=True)))
    def sha(k):return hashlib.sha256(b(k)).hexdigest()
    r=receipt('packets526.b64')
    need(r['schema']=='P526-v1'and r['complete']and r['removed']and r['phase']=='complete')
    need(r['program']==sha('run526.py'))
    for name,relative in [('transport526.py',''),('choose525.py','../work525/'),('codec497.py','../work497/')]:
        need(sha(relative+name)==r['code'][name])
    old=receipt('../work501/multi501.b64')
    def fix(rows):
        return [{k:v for k,v in d.items()if k not in ('wall','cpu')} for d in rows]
    need(fix(old['seeds'])==fix(r['seeds'])and r['pre']==old['pre'])
    targets={x['seed']:x['states'][-1] for x in old['seeds']}
    need(targets[2963]==json.loads(b('../work524/owner524.json'))['versions'][1]['payload'])
    plans=json.loads(b('../work525/results525.json'))['hcsn']['rows']
    index={(x['seed'],x['cache']):x for x in plans}
    profiles=('cold','full','striped','three_recent_partial')
    want=[(s,k,u)for s in [2963,2965,2967]for k in profiles for u in (4096,16384)]
    need([(x['seed'],x['cache'],x['unit'])for x in r['cases']]==want)
    stats=defaultdict(lambda:[0]*6)
    observed={}
    for x in r['cases']:
        s=x['seed'];profile=x['cache'];u=x['unit']
        path=list(map(int,x['assignment']))
        need(len(path)==25)
        mask=sum(1<<(j-1)for j in set(path)if j)
        need(x['mask']==mask and x['directory']==39+35*25+32*mask.bit_count())
        need(x['body']+x['directory']==x['encoded']<=x['single']<=index[s,'cold']['encoded'])
        need(x['event']==dict(target=targets[s],bytes=100352,chunks=7,refs=mask.bit_count()))
        need(x['old_bytes']==100352*{'cold':0,'full':4,'striped':1,'three_recent_partial':2}[profile])
        for i,j in enumerate(path):
            if not j:continue
            chunk=i*4096//u
            valid=dict(cold=0,full=15,striped=1<<(chunk%4),three_recent_partial=14&~(1<<(1+chunk%3)))[profile]
            need(1<=j<=4 and valid&(1<<(j-1)))
        if u==4096:need(all(x[k]==index[s,profile][k]for k in ['encoded','body','directory','mask','single','assignment']))
        observed[s,profile,u]=x['wire']
        if u==16384 and profile in ('cold','full'):need(observed[s,profile,4096]==x['wire'])
        sums=stats[profile+'-'+str(u)]
        for i,n in enumerate((x['old_bytes'],x['body'],x['directory'],x['encoded'],x['single'],x['single']-x['encoded'])):
            sums[i]+=n
    return dict(totals=stats,receiver_processes=len(want),returned_chunks=7*len(want),
                restored_bytes=len(want)*100352,matched_plans=12,reference_states=15,
                identical_in_both_units=sum(observed[s,k,4096]==observed[s,k,16384] for s in targets for k in profiles),
                receipt=hashlib.sha256(b('packets526.b64').strip()).hexdigest())
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
