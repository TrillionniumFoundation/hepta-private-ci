"""Read-only comparisons of saved values; no model, optimizer or DAG recurrence."""
import gzip,hashlib,json,sys,time
from fractions import Fraction as F
from pathlib import Path
start=time.perf_counter();cpu=time.process_time()
event,r3=map(Path,sys.argv[1:]);out=Path(__file__).resolve().parent.parent
def ident(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read(p,pin=None):
 b=p.read_bytes()
 if pin is not None:assert ident(b)==pin,str(p)
 return json.loads(gzip.decompress(b) if p.suffix=='.gz' else b)
def save(p,o):
 b=(json.dumps(o,sort_keys=True,separators=(',',':'))+'\n').encode()
 with p.open('xb') as f:f.write(b)
 return ident(b)
m=read(event/'COMPLETED_EVIDENCE_MANIFEST.json',{'bytes':20546,'sha256':'336af6d67db193748be2fff841604a134f3886efc3cd90db5f13c693fb06e596'})
im=read(event/'public/INPUT_MANIFEST.json',{'bytes':27287,'sha256':'d6a31a74b3869762e11ab0025ad7546c907e0cf71e658b8903c53b4fa716a8cb'})
pins={(x['root'],x['path']):{k:x[k] for k in ('bytes','sha256')} for x in im['files']}
s=read(event/'private/COMPLETE_REPLAY_RESULT.private.json',m['files']['private/COMPLETE_REPLAY_RESULT.private.json'])
rows=[];bindings=[];unique=set();rootworlds=[];gainworlds=[];checked=0;same=True
for w in s['world_summaries']:
 wid=f"{w['phase']}_{int(w['index']):02d}";prefix=f"{int(w['world']):02d}_{wid}";wp=f'inputs/base/private/worlds/{wid}_inputs.json.gz';vp=f'private/replay/{prefix}_values.private.json.gz'
 world=read(r3/wp,pins['r3',wp]);root=int(world['root']);n=len(world['states']);assert n==w['states'];v=read(event/vp,m['files'][vp])
 row={'world_id':wid,'world_ordinal':w['world'],'phase':w['phase'],'index':w['index'],'states':n,'root_index':root,'changed_actions_from_verified_original_summary':w['changed_actions_vs_R3_and_reference'],'laws':{}}
 gains={};hasroot=False;hasgain=False
 for law in ('independent','learned'):
  a=list(map(F,v[law]['candidate']));b=list(map(F,v[law]['reference']));assert len(a)==len(b)==n;d=[x-y for x,y in zip(a,b)];checked+=n
  c={'improved_states':sum(x>0 for x in d),'unchanged_states':sum(x==0 for x in d),'decreased_states':sum(x<0 for x in d),'minimum_delta_exact':str(min(d)),'maximum_delta_exact':str(max(d)),'root_delta_exact':str(d[root])}
  assert c==w['laws'][law]['vs_reference'];row['laws'][law]=c;gains[law]={i for i,x in enumerate(d) if x>0};hasroot=hasroot or d[root]>0;hasgain=hasgain or bool(gains[law])
  unique.update((int(w['world']),i) for i in gains[law])
 same=same and gains['independent']==gains['learned']
 if hasroot:rootworlds.append(wid)
 if hasgain:gainworlds.append(wid)
 rows.append(row);bindings.append({'saved_values':vp,'saved_values_identity':m['files'][vp],'original_world':wp,'original_world_identity':pins['r3',wp]})
assert checked==26904 and len(rows)==33
totals={k:sum(c[k] for r in rows for c in r['laws'].values()) for k in ('improved_states','unchanged_states','decreased_states')};assert totals=={'improved_states':20,'unchanged_states':26884,'decreased_states':0}
private={'schema':'hepta.q147-postrun-world-audit.v1','rows':rows,'input_bindings':bindings,'root_improvement_world_ids':rootworlds,'state_improvement_world_ids':gainworlds,'unique_improved_states':len(unique),'same_improved_state_sets_in_both_laws':same,'totals':totals,'new_Actor_DAG_solver_candidate_calls':0,'posthoc_readonly':True}
pid=save(out/'private/WORLD_GAIN_ACCOUNTING.private.json',private)
public={'schema':'hepta.q147-postrun-world-counts.v1','worlds':33,'root_improvement_world_count':len(rootworlds),'state_improvement_world_count':len(gainworlds),'improved_root_law_count':sum(F(c['root_delta_exact'])>0 for r in rows for c in r['laws'].values()),'unique_improved_states':len(unique),'same_improved_state_sets_in_both_laws':same,'totals':totals,'saved_value_pairs_compared_exactly':checked,'new_Actor_DAG_solver_candidate_calls':0,'private33world_table':pid,'posthoc_readonly_wall_seconds':time.perf_counter()-start,'posthoc_readonly_CPU_seconds':time.process_time()-cpu}
save(out/'public/WORLD_GAIN_ACCOUNTING_PUBLIC.json',public)
print(json.dumps({'root_worlds':rootworlds,'gain_worlds':gainworlds,'summary':public}),flush=True)
