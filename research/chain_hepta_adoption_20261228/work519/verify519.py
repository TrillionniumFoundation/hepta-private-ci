"""Reconcile observed sparse-update costs without using any source weights or text."""
from pathlib import Path
import base64,hashlib,json,sys,zlib
def need(ok,k):
    if not ok:raise ValueError(k)
def load(raw):return json.loads(zlib.decompress(base64.b64decode(raw.strip(),validate=True)))
def stable(r):
    return {k:v for k,v in r.items()if k not in ('cpu_ns','wall_ns','wall','cpu')}
def check(d,prev,public):
    v=load(d);p=load(prev)
    sizes=29312 if public else 25088
    steps=(0,100,200,300,400,399)
    seeds=[2963,2965,2967]
    if public:
        need(v['schema']=='P519-control-v1'and v['phase']=='complete' and v['source']==p['source'],'control')
        need([stable(r)for r in v['runs']]==[stable(r)for r in p['runs']] and v['states']==p['states'],'reference')
        hist={int(k):z for k,z in p['states'].items()}
    else:
        need(v['schema']=='P519-v1'and v['phase']=='complete'and v['removed']and v['complete'],'native')
        need([stable(r)for r in v['seeds']]==[stable(r)for r in p['seeds']] and v['pre']==p['pre'],'trace')
        hist={r['seed']:r['states']for r in p['seeds']}
    need(set(hist)==set(seeds) and len({h for row in hist.values()for h in row})==15,'state census')
    previous={tuple(g['key']):g for g in p['cases']}
    pairs=[[s,seeds[(i+1)%3] if j==400 else s,j]for i,s in enumerate(seeds)for j in steps]
    need([g['key']for g in v['cases']]==pairs,'paired design')
    parts=(sizes+1023)//1024
    rows=[]
    for g in v['cases']:
        key=tuple(g['key'])
        seed,origin,step=key
        need(g['target']==hist[seed][4] and len(g['base'])==64,'target')
        if step!=399:
            old=previous[key]
            need(g['base']==hist[origin][step//100] and old['sizes']==g['size'][:5],'identity and lengths')
            need(sum(old['length'][0])==g['first3'] and sum(old['length'][1])==g['prior'],'choices')
        else:need(g['base']not in hist[origin],'penultimate')
        n=g['changed'];z=g['size']
        need(0<=g['changed_pieces']<=parts and 0<=n<=sizes and 0<=g['min_changed']<=n//parts,'counts')
        need(z[0]==4*sizes and z[5]==sizes//8+4*n and z[6]==6*n and len(z)==9,'word accounting')
        need(0<g['best']<=min(g['prior'],g['sparse']) and g['sparse']<=min(z[5:]),'combined')
        need(g['prior']<=min(z[:5])and g['prior']<=g['first3']<=min(z[:3]),'previous')
        selected=sum(c in '5678'for c in g['choices'])
        need(len(g['choices'])==parts and set(g['choices'])<=set('012345678') and (g['best']<g['prior'])==(selected>0),'selection')
        rows.append([seed,step,n,sizes-n,g['changed_pieces'],g['prior'],g['sparse'],g['best'],selected,z[5],z[6]])
    buckets={}
    for step in steps:
        sub=[r for r in rows if r[1]==step]
        buckets[str(step)]=[sum(r[i]for r in sub)for i in (2,3,5,6,7,8)]
    return dict(words=sizes,pieces=parts,identical_prior_pairs=len(previous),new_pairs=3,rows=rows,
        groups=buckets,best_sparse_selected=sum(r[8]for r in rows),net_savings=sum(r[5]-r[7]for r in rows),
        piece_roundtrips=len(rows)*parts*9,receipt=hashlib.sha256(d.strip()).hexdigest())
def main():
    if len(sys.argv)==4:
        data,prev=sys.argv[2:]
        return check(data.encode(),prev.encode(),sys.argv[1]=='public')
    p=Path(__file__).resolve().parent
    def body(f):return (p/f).read_bytes()
    return dict(native=check(body('sparse519.b64'),body('../work501/multi501.b64'),False),
        public=check(body('control519.b64'),body('../work502/control502.b64'),True))
if __name__=='__main__':print(json.dumps(main(),sort_keys=True,indent=2))
