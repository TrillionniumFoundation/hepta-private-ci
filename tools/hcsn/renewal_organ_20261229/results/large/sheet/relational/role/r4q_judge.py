"""Locked AST subset. Every numerator retains its whole-projection denominator."""
from collections import Counter,defaultdict
from pathlib import Path
import json,gzip,math,hashlib,gc
from r4q_source import opened,roster,Database,fingerprint
from r4q_ir import label,execute,Outside
from r4q_predict import ARMS
from sheet_split import check,canonical,write,sha
COMPARISONS=('free','parent','one_table','shortest','unweighted','erase','back','ewma','expiry')
def sign(values):
    w=sum(v>0 for v in values);l=sum(v<0 for v in values);n=w+l
    num=sum(math.comb(n,k)for k in range(w,n+1))
    return dict(wins=w,losses=l,ties=len(values)-n,p=num/2**n,
        below_adjusted=20*len(COMPARISONS)*num<=2**n)
class Groups:
    def __init__(self):self.parent={};self.names={}
    def top(self,k):
        self.parent.setdefault(k,k)
        while self.parent[k]!=k:k=self.parent[k]
        return k
    def add(self,k,text):
        h=fingerprint(text)
        old=self.names.setdefault(h,k)
        lo,hi=sorted([self.top(k),self.top(old)])
        self.parent[hi]=lo
def categories(g):
    labels=['supported']
    if g['e']:
        labels.append('join')
        if g['g']or g['h']or g['w']or g['o']or g['l']:labels.append('composed')
        if len(g['t'])>2:labels.append('three_plus')
        for k,n in [('g','group'),('h','having'),('w','filter'),('o','order')]:
            if g[k]:labels.append('join_'+n)
    else:labels.append('single')
    if len(g['s'])>1:labels.append('multiple')
    return labels
def judge(a,h):
    from r4q_main import audit
    folder=a.run/a.split
    raw=(folder/'r4q_seal.json').read_bytes()
    check(sha(raw)==a.seal,'forecast')
    seal=json.loads(raw)
    check(seal['protocol']==h==audit(a)and seal['split']==a.split and seal['release']==a.release,'protocol')
    check(seal['policy']==a.policy==sha((a.run/'r4q_veto.json').read_bytes()),'veto seal')
    digest=hashlib.sha256();pred=[]
    with gzip.open(folder/'private_predictions.gz','rb')as stream:
        for line in stream:
            p=json.loads(line)
            check(set(p)==set(ARMS),'arms')
            check(p['rollback']==p['parent'],'rollback')
            digest.update(line);pred.append(p)
    check(digest.hexdigest()==seal['predictions'],'prediction digest')
    src=opened(a)
    q,keep,meta=roster(a,src)
    check(meta==seal['data']and len(q)==len(pred),'projection')
    gold=src.labels()
    check(q==[(r['db_id'],r['question'])for r in gold],'label alignment')
    by_db=defaultdict(list);group=Groups()
    for i,((k,text),ok)in enumerate(zip(q,keep,strict=True)):
        if ok:group.add(k,text)
        by_db[k].append(i)
    sums=defaultdict(lambda:defaultdict(Counter));coverage=Counter()
    rejected=Counter();off=Counter();tests=Counter();checks=Counter()
    clusters=defaultdict(Counter);per_db=defaultdict(Counter)
    auth=hashlib.sha256()
    for k,indices in sorted(by_db.items()):
        db=Database(src,k);owner=group.top(k)
        auth.update(canonical([k,db.sha]))
        for i in indices:
            clean=keep[i]
            sets=['all']+(['kept']if clean else [])
            try:g=label(db.info,gold[i]['sql'])
            except Outside as exc:
                rejected['all_'+str(exc)]+=1
                if clean:rejected['kept_'+str(exc)]+=1
                g=None
            supported=g is not None
            if clean and supported:sets.extend(categories(g))
            coverage.update(sets)
            outputs={};hit={}
            def runonce(p):
                sig=canonical(p)
                if sig not in outputs:outputs[sig]=execute(db,p)
                return outputs[sig]
            direct=staged=None
            if supported:
                direct,d=runonce(g)
                staged,e=execute(db,g,True)
                if clean:
                    off['direct_'+d]+=1;off['staged_'+e]+=1
                    checks.update(n=1,empty=direct is not None and not direct,
                                  direct_staged=direct is not None and direct==staged,
                                  both=direct is not None and staged is not None,
                                  disagreement=direct is not None and staged is not None and direct!=staged,
                                  ordered_mismatch=bool(g['o'])and direct is not None and staged is not None and direct!=staged,
                                  limit_mismatch=bool(g['l'])and direct is not None and staged is not None and direct!=staged)
            arm=pred[i]
            for name in ARMS:
                p=arm[name]
                structural=supported and p==g
                executable=False;matched=False
                if supported:
                    result,reason=runonce(p)
                    executable=result is not None
                    matched=executable and result==direct
                joint=bool(structural and matched);hit[name]=int(joint)
                multi=bool(p and p['e'])
                for key in sets:
                    sums[key][name].update(issued=p is not None,joins=multi,logical=structural,
                        executed_if_supported=executable,denotation=matched,joint=joint,
                        two_plans=joint and direct==staged,nonempty=joint and bool(direct))
            if clean and supported and g['e']and hit['main']:
                detached,dr=execute(db,g,True,True)
                restored,rr=execute(db,g,True)
                checks.update(join_hits=1,disconnected=detached is not None,
                    sensitive=detached is not None and staged is not None and detached!=staged,
                    restored=restored is not None and restored==staged,stable=restored is not None and restored==staged==direct)
            for name in COMPARISONS:
                delta=hit['main']-hit[name]
                for key in sets:
                    sums[key][name].update(main_gain=delta>0,main_loss=delta<0)
                if clean:
                    clusters[name][owner]+=delta;per_db[name][k]+=delta
                    tests[name]+=int(arm[name]!=arm['main'])
        db.close();gc.collect()
    src.close()
    check(auth.hexdigest()==seal['database'],'database')
    check(coverage['all']==meta['counts']['n']and coverage['kept']==meta['counts']['kept'],'denominator')
    check(coverage['kept']==coverage['supported']+sum(n for k,n in rejected.items()if k.startswith('kept_')),'subset')
    for key in ('all','kept','supported','join','composed','single'):
        for name in COMPARISONS:
            v=sums[key][name]
            check(v['joint']+v['main_gain']-v['main_loss']==sums[key]['main']['joint'],'pair totals')
    stats={n:dict(group=sign(list(clusters[n].values())),database=sign(list(per_db[n].values())))for n in COMPARISONS}
    rec=dict(protocol=h,forecast=a.seal,split=a.split,counts=coverage,stats=sums,controlled=stats,unsupported=rejected,
        reference=off,execution=checks,changes=tests)
    print('result',write(folder/'r4q_score.json',rec))
    print(coverage,checks,off)
    for k in ARMS:
        print(k,*(sums[name][k]['joint']for name in ('all','kept','join','composed','join_group','join_filter','three_plus','single')),
              sums['kept'][k]['main_gain'],sums['kept'][k]['main_loss'])
    return rec
