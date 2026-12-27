"""Inspect sealed first-token evaluation, without the generation endpoint."""
from probe import *

def first():
    r=json.loads((OUT/'tokens.json').read_bytes())
    require(r['job']=='tokens' and r['base_verified'] and r['restored'] and not r['activation'],'unsealed')
    cfg=(OUT/'config.json').read_bytes()
    info=json.loads(cfg)
    require(info['probe']==sha(Path('probe.py').read_bytes()) and info['meta']['code']==sha(Path('driver.py').read_bytes()),'code')
    require(r['inputs']==sha(cfg) and len(r['records'])==32 and len(dict(r['records']))==32,'records')
    doc=dict(code=sha(Path(__file__).read_bytes()),config=info,seal=sha(pack(r)),next={},paired={},inputs={},activation=False)
    tasks=probes()
    groupset=['all',*dict.fromkeys(x['kind'] for x in tasks)]
    require(digest(tasks)==info['meta']['tasks']==PIN,'task')
    stats={}
    hashes={}
    for k in ARMS:
        obs=[]
        for j,rows in groups(tasks):
            path=OUT/f'{k}-next-{j:02d}.json'
            raw=path.read_bytes()
            require(dict(r['records'])[path.name]==sha(raw),'subrecord')
            q=json.loads(raw)['body']
            m=hashes.setdefault(k,q['context']['weights'])
            data=valid(path,dict(config=sha(cfg),phase='next',arm=k,j=j,weights=m))
            require(doc['inputs'].setdefault(str(j),data['inputs'])==data['inputs'],'prompt IDs')
            for t,w,u,v in zip(rows,data['scores'],data['argmax'],data['restricted'],strict=True):
                a=int(t['target'])
                require(int(np.argmax(w))==v and abs(sum(math.exp(b) for b in w)-1)<1e-12,'digit normalization')
                obs.append(dict(correct=int(v==a),top1=int(u==15+a),nll=-w[a]))
        stats[k]=obs
        result={}
        for group in groupset:
            sub=[a for a,t in zip(obs,tasks) if group in ['all',t['kind']]]
            result[group]=roll(sub)
            result[group]['nll']/=len(sub)
        doc['next'][k]=result
    for j,k in enumerate(['lower','upper']):
        require(hashes[k][j]==hashes['both'][j] and hashes[k][1-j]==hashes['base'][1-j],'matrix split')
    require(all(a!=b for a,b in zip(hashes['base'],hashes['both'])),'no change')
    for metric in ['correct','top1']:
        d={k:[v[metric] for v in t] for k,t in stats.items()}
        doc['paired'][metric]={k:paired(d['base'],d[k]) for k in ARMS[1:]}
    doc['weights']=hashes
    store(OUT/'first.json',doc)
    print(pack(doc).decode())
if __name__=='__main__':first()
