"""Reconstruct each run from the append order without importing the owner."""
from pathlib import Path
import hashlib,collections,json,sys
def need(ok,msg):
 if not ok:raise ValueError(msg)
def vector(d):
 need(set(d)=={'dense_macs','neural_calls','events','output_bytes'} and all(type(v)is int and v>=0 for v in d.values()),'axes')
 return dict(d)
def case(c):
 d=c['details'];o=d.get('owner',d);r=o['run'];op={};process={};pending={};status={}
 need(c['passed']is True and o['events'][0]['kind']=='create_run','run')
 balance=vector(r['initial']);byoutcome={};totals=collections.Counter()
 changes=collections.Counter()
 for i,e in enumerate(o['events'],start=1):
  need(e['sequence']==i and e['run_id']==r['run_id'],'order')
  name=e['process_id'];k=e['kind'];t=e['payload']
  changes[k]+=1
  if i==1:
   need(vector(t['limits'])==balance,'initial')
   continue
  if k=='register':
   need(name not in process and t['revision']==t['epoch']==0 and t['process_id']==name and t['run_id']==r['run_id'],'register')
   process[name]=t;status[name]='active'
  elif k=='restore':
   old=process[name]
   need(status[name]=='active' and t==dict(old,epoch=old['epoch']+1),'restore')
   process[name]=t
  elif k=='admit':
   key=t['operation_id'];old=process[name]
   need(status[name]=='active' and key not in op and len(op)<r['maximum_operations'],'admit')
   f=t['frontier']
   need(f==dict(old,revision=old['revision']+1),'rev')
   cost=vector(t['cost'])
   for axis in balance:
    balance[axis]-=cost[axis]
    need(balance[axis]>=0,'negative balance')
   process[name]=f;pending[name]=key;status[name]='pending'
   op[key]=dict(ticket=t,run_id=r['run_id'],process_id=name,operation_id=key,outcome='pending',result_digest=None)
  elif k=='complete':
   key=t['operation_id'];f=t['frontier'];out=t['outcome']
   need(status[name]=='pending'and pending.pop(name)==key and out in ('failed','succeeded','stopped'),'finish')
   need(f==dict(process[name],state_digest=f['state_digest']),'complete frontier')
   op[key].update(outcome=out,result_digest=f['state_digest'])
   process[name]=f;status[name]='active'if out=='succeeded'else out
  else:raise ValueError('event')
 need(len(op)==r['used_operations']==len(o['operations']) and vector(r['remaining'])==balance,'ledger')
 need({a['operation_id']:a for a in o['operations']}==op,'materialized operations')
 need({p['process_id'] for p in o['processes']}==set(process)and len(o['processes'])==len(process),'processes')
 for p in o['processes']:
  name=p['process_id']
  need(all(p[k]==v for k,v in process[name].items()) and p['status']==status[name] and p['pending_operation']==pending.get(name),'process state')
 for key,v in op.items():
  outcome=v['outcome'];totals[outcome]+=1
  dest=byoutcome.setdefault(outcome,{a:0 for a in balance})
  for axis in balance:dest[axis]+=v['ticket']['cost'][axis]
 for axis in balance:
  need(r['initial'][axis]==balance[axis]+sum(u[axis] for u in byoutcome.values()),'partition')
 if 'workers'in d:
  need(len(d['workers'])==len({w['pid'] for w in d['workers']})==2 and sum(w['accepted']is True for w in d['workers'])==1,'exclusive')
 if c['name']=='crash_after_admit':need(d['injected_exit_code']==23 and totals=={'pending':1},'crash')
 return dict(name=c['name'],race='workers'in d,events=dict(changes),outcomes=dict(totals),by_outcome=byoutcome,remaining=balance)
def audit(file):
 raw=file.read_bytes();q=json.loads(raw)
 need(q['schema']=='hepta.shared-budget-qualification.v1'and q['all_passed'] and q['source_unchanged'],'qualification')
 need(q['actual_model_calls']==q['training_steps']==0,'scope')
 need(q['sources']==json.loads((Path(__file__).parent/'sources.json').read_bytes()),'source')
 rows=[case(c)for c in q['cases']]
 need(len(rows)==len({r['name'] for r in rows})==14 and sum(c['race']for c in rows)==8,'schedule')
 totals=collections.Counter();events=collections.Counter()
 for r in rows:totals.update(r['outcomes']);events.update(r['events'])
 need(totals=={'succeeded':8,'failed':1,'stopped':1,'pending':3},'status totals')
 return dict(sha256=hashlib.sha256(raw).hexdigest(),events=dict(events),outcomes=dict(totals),cases=rows)
if __name__=='__main__':
 print(json.dumps(audit(Path(sys.argv[1])),sort_keys=True,separators=(',',':')))
