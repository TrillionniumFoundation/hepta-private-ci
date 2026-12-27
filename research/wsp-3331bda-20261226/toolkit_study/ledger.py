"""Reconcile the fixed paper's printed ledger with the public master file."""
import json,re,hashlib,sys,math
from statistics import mean
from collections import Counter,defaultdict
from pathlib import Path
REV='ca2afba7a241038b22952af3921e6131fb4e285f'
PINS={'paper/appendix_ledger_table.tex':'504e475b1450f6a5a28b2d8ac6ac99ebb23cd4e8b97f2c4c35cfc2638ce19a27',
      'results/paper2_master_summary.json':'8b6cfd8f84517aec906c3562dc24332ae2b7983e7f38ce2ae59681a348ff29fe'}
NAMES={'claude-haiku-5-5':'Haiku 5.5','claude-sonnet-5-5':'Sonnet 5.5','gpt-6-astra':'gpt-6-astra'}
ARMS=['raw','hints','sdk','cli','mcp']
GPT='gpt-6-astra'
def get(folder,name):
    b=(folder/name).read_bytes()
    assert hashlib.sha256(b).hexdigest()==PINS[name]
    return b.decode()
def parse(content):
    out={}
    for row in content.splitlines():
        if not row.startswith('\\texttt{TR'):continue
        t,model,arm,rep,score,wall,cost,turns,calls,status=row.replace('\\texttt{','').replace('}','').split(' & ')
        status=status.split()[0]
        assert rep.startswith('r') and arm in ARMS and model in NAMES.values()
        assert status in ('TIMEOUT','PASS') or status.startswith('QUAR(')
        key=(t,model,arm,int(rep[1:]))
        assert key not in out
        v=float(score)
        assert 0<=v<=1 and (v==0 or status=='PASS')
        out[key]=(v,status,'(Y)' in calls)
    return out
def inspect(folder):
    ledger=parse(get(folder,'paper/appendix_ledger_table.tex'))
    data=json.loads(get(folder,'results/paper2_master_summary.json'))
    master={}
    off=[]
    for r in data['runs']:
        key=(r['task'],NAMES[r['model']],r['arm'],int(r['sample']))
        assert key not in master and key in ledger
        master[key]=r
        score,status,used=ledger[key]
        err=abs(score-r['s_wb_eff'])
        if err>.00015 or status.startswith('QUAR')!=bool(r['quarantined']):off.append((key,err))
    assert len(master)==data['n_runs']
    all_tasks=set()
    by_model=defaultdict(Counter)
    groups=defaultdict(list)
    gaps=Counter()
    for (t,m,a,k),(s,status,used) in ledger.items():
        all_tasks.add(t)
        kind=status.split('(')[0]
        c=by_model[m]
        c[kind]+=1
        if kind!='TIMEOUT':
            if (t,m,a,k) in master:c['matched']+=1
            else:
                c['not_in_master']+=1;gaps[t]+=1
        if m==GPT and kind=='PASS':groups[t,a].append(s)
    tasks=sorted(t for t in all_tasks if all((t,k) in groups for k in ARMS))
    # Printed scores only. Equal weight per task. Keep repeated cells visible.
    def pool(name,reducer):
        scores={t:{a:reducer(groups[t,a]) for a in ARMS} for t in tasks}
        average={a:mean(row[a] for row in scores.values()) for a in ARMS}
        comparison={}
        for ref in ('raw','hints'):
            comparison[ref]={}
            for a in ARMS[2:]:
                changes=[row[a]-row[ref] for row in scores.values()]
                comparison[ref][a]=dict(up=sum(d>0 for d in changes),equal=sum(d==0 for d in changes),
                                      down=sum(d<0 for d in changes),avg=mean(changes))
        return dict(macro=average,versus=comparison)
    out=dict(script=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),commit=REV,sources=PINS,
             tasks=len(all_tasks),ledger=len(ledger),master=len(master),models=by_model,
             unmatched_by_task=gaps,disagreements=off,complete_gpt_pass_tasks=tasks,
             repeated_pass={t+'_'+a:len(v) for (t,a),v in groups.items() if len(v)>1},
             gpt_pass={k:pool(k,fn) for k,fn in [('average',mean),('first',lambda g:g[0]),('last',lambda g:g[-1])]})
    assert len(ledger)==234 and len(tasks)==5
    return out
if __name__=='__main__':
    assert __debug__
    print(json.dumps(inspect(Path(sys.argv[1])),sort_keys=True,indent=2))
