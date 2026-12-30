"""Validate crossover logs and recompute all paired statistics from the retained raw clocks."""
from pathlib import Path
import sys,json,collections
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from meter_repeat import schedule
from meter_score import q,e,need,path
from meter_review import sign

def recheck(doc):
    q.install()
    bins=collections.defaultdict(list)
    inventory=iter(doc['records'])
    for occupied in (0,1):
        for chan,d,i,order in schedule(occupied):
            head,rows=e.cases('repeat8-'+chan,d,'mimic',i)
            tag,cells=next(inventory)
            need(tag==[occupied,chan,d,i],'paired sample')
            v={}
            for n in set(order):
                trace,_=path(d,head,rows,n)
                v[n]={'id':e.digest([[r[1],r[0]] for r in trace]),'queries':sum(r[0]for r in trace),
                       'total':[0,0],'service':[0,0],'gc':[0,0]}
            for slot,(name,h,inner,service,cost,num) in zip(order,cells,strict=True):
                need(name==slot and h==v[slot]['id'] and num>=0,'actions and assignments')
                for j in (0,1):
                    need(inner[j]>=service[j]>0 and cost[j]>0,'clock')
                    for values,field in [(inner,'total'),(service,'service'),(cost,'gc')]:
                        v[slot][field][j]+=values[j]
            bins[f'{occupied}/{chan}/{d}'].append(v)
    need(next(inventory,None) is None,'extra records')
    result={}
    for key,group in bins.items():
        results={'queries':[sum(x[name]['queries'] for x in group) for name in ('prior','bank')]}
        for i,name in enumerate(('wall','cpu')):
            items={}
            for t in ('total','service','gc','inclusive'):
                def stat(v):return v[t][i] if t!='inclusive' else v['gc'][i]+v['total'][i]
                ref=[stat(u['prior']) for u in group]
                actual=[stat(u['bank']) for u in group]
                diff=[a-b for a,b in zip(ref,actual)]
                items[t]=dict(prior=sum(ref),bank=sum(actual),gain=sum(diff),sign=sign(diff),
                      median2=sum(sorted(diff)[11:13]),worst=min(diff))
            results[name]=items
        result[key]=results
    return dict(boot=doc['boot'],panels=result,canonical=e.digest(doc))
if __name__=='__main__':
    data=Path(sys.argv[1]) if len(sys.argv)==2 else ROOT/'meter_repeat.json'
    print(e.code(recheck(json.loads(data.read_bytes()))).decode())
