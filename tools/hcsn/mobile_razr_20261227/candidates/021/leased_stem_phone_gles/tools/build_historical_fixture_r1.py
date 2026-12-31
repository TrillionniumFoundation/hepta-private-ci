#!/usr/bin/env python3
"""Convert frozen historical numeric replay to an immutable GPU probe fixture.
No model call, fitting, device operation, or UI/text export.
"""
from pathlib import Path
import hashlib,io,json,math,struct
R=Path('/home/qq/hepta-razr-final-e20-20261229')
D=R/'hcsn-renewal-holdout020-r1'
O=Path(__file__).resolve().parent
assert O==Path('/tmp/hepta-renewal-gles-phone-e20-20261231')
O.chmod(0o700)
def sha(b):return hashlib.sha256(b).hexdigest()
def pin(p):
 p=Path(p);b=p.read_bytes();return {'path':str(p),'bytes':len(b),'sha256':sha(b)}
def read(path,h):
 p=Path(path);assert p.is_file() and not p.is_symlink();b=p.read_bytes();assert sha(b)==h,str(p);return b
def save(p,v):
 with p.open('x',encoding='utf-8') as f:json.dump(v,f,ensure_ascii=False,indent=2);f.write('\n')
def main():
 raw=read(D/'experiment-r1/events.private.bin','57f7f8ce523f6bb6877be7cee56a2dcdf9049072198cdd62f6b2fa032bb65196')
 ref=json.loads(read(D/'experiment-r1/REFERENCE-REPLAY.private.json','4bea1fff93f03384747e9cff9aea5892767f9a1e356c25865513ebf93e8f1d1b'))
 plan=json.loads(read(D/'experiment-r1/PLAN.private.json','473116c34804a9b54db06eafab42ce3858e0f83ead2029f3502fecc9459e64f8'))
 policy=json.loads(read(D/'EVALUATION-POLICY.json','03f29b3155dd9eb0455c65c3d03fcb3ad4bfb5aa51ac9d40ac66528caded35ab'))
 assert ref['pass'] and ref['teacher_forced_historical_replay'] and not ref['business_action_selected']
 assert len(ref['rows'])==41 and len(plan['episodes'])==3
 labels={x['candidate_key']:x for x in plan['labels'] if x['partition']=='holdout'}
 assert len(labels)==5 and all(x['head'] in (21,22,23) and x['target']==1 for x in labels.values())
 f=io.BytesIO(raw)
 def take(n):
  v=f.read(n);assert len(v)==n,'truncated original binary';return v
 def num(fmt):return struct.unpack('>'+fmt,take(struct.calcsize('>'+fmt)))[0]
 def string():
  n=num('i');assert 0<n<=4096;v=take(n).decode('utf-8');return v
 assert take(8)==b'HPSR0001' and num('i')==3
 rows=[];episodes=[];seen=set();index={};source_events=0
 role={'create_note':'CREATE','title_value':'TITLE','body_value':'BODY','reopen_exact_title':'REOPEN',
       'goal_verified':'FINISH','dismiss_authentication':'DISMISS_AUTHENTICATION'}
 def append(ep,eid,kind,semantic,ordinal,j,selected,at,parent,dt,x):
  idx=len(rows);a=ref['rows'][idx]
  assert a['episode_id']==ep and a['event_id']==eid and a['kind']==kind and a['role']==semantic
  assert a['ordinal']==ordinal and a['row_index']==j and a['legacy_selected'] is selected and a['original_elapsed_ms']==at
  assert len(x)==32 and all(math.isfinite(v) and abs(v)<=1 for v in x) and math.isfinite(dt) and 0<=dt<=1e6
  if parent>=0:assert parent<idx and rows[parent]['episode_id']==ep and a['parent_state_sha256']==ref['rows'][parent]['next_state_sha256']
  else:assert a['state_cursor']==1
  parent_time=0 if parent<0 else ref['rows'][parent]['state_physical_time']
  assert struct.pack('>d',parent_time+dt)==struct.pack('>d',a['state_physical_time']),'exact original elapsed arithmetic'
  assert a['state_cursor']==(1 if parent<0 else ref['rows'][parent]['state_cursor']+1)
  key=eid+':'+str(j)
  rows.append({'episode_id':ep,'event_id':eid,'role':semantic,'kind':kind,'ordinal':ordinal,'row_index':j,
    'legacy_selected':selected,'original_elapsed_ms':at,'parent_index':parent,'elapsed':dt,'inputs32':x,
    'row_commitment':sha((ep+'\n'+key+'\n'+kind).encode()),'reference':a,'primary':labels.get(key)})
  if kind=='candidate':index[key]=idx
  return idx
 for ep_index in range(3):
  ep=string();complete=bool(num('?'));deadline=num('q');count=num('i')
  assert ep==plan['episodes'][ep_index]['episode_id'] and complete==plan['episodes'][ep_index]['original_complete_success']
  assert 0<count<=256;start=len(rows);adopted=-1;adopted_at=-1;pending=None;pending_at=-1;last=-1;closed=False
  for ordinal in range(count):
   n=num('i');kind=num('i');eid=string();semantic=string();at=num('q');adopt=num('i');sign=num('i')
   assert n==ordinal and not closed and eid not in seen and at>=last and 0<=at<deadline
   seen.add(eid);last=at;source_events+=1
   if adopted_at<0:adopted_at=at
   if kind==1:
    assert adopt==-1 and sign==0;count_rows=num('i');assert 2<=count_rows<=64;pending=[];pending_at=at
    selected_count=0
    for j in range(count_rows):
     rr=string();selected=bool(num('?'));selected_count+=selected;x=[num('d') for _ in range(32)]
     assert x[0]==0 and x[31]==1 and all(0<=v<=1 for v in x)
     pending.append(append(ep,eid,'candidate',rr,ordinal,j,selected,at,adopted,(at-adopted_at)/1000.0,x))
    assert selected_count==1
   elif kind in (2,3):
    assert sign in (-1,1)
    if adopt>=0:
     assert pending is not None and adopt<len(pending);adopted=pending[adopt];adopted_at=pending_at
     assert rows[adopted]['legacy_selected'] and rows[adopted]['role']==role[semantic];pending=None
    else:assert kind==2 and semantic=='leave_created_editor' and pending is None
    x=[0.0]*32;x[0]=float(sign)
    adopted=append(ep,eid,'receipt',semantic,ordinal,-1,False,at,adopted,(at-adopted_at)/1000.0,x);adopted_at=at
    if kind==3:assert semantic=='goal_verified';closed=True
   else:
    assert kind in (4,5) and adopt==-1 and sign==0;pending=None
    if kind==5:closed=True
  assert closed and pending is None
  episodes.append({'id':ep,'first':start,'rows':len(rows)-start,'complete_original_success':complete})
 assert f.read()==b'' and len(rows)==len(ref['rows'])==41
 pairs=[];head={'CREATE':21,'TITLE':22,'BODY':22,'REOPEN':21,'FINISH':23,'OBSERVE':20,'DISMISS_AUTHENTICATION':21}
 for key,label in labels.items():
  idx=index[key];row=rows[idx];siblings=[i for i,x in enumerate(rows) if x['event_id']==row['event_id'] and x['kind']=='candidate' and i!=idx]
  assert len(siblings)==1 and row['legacy_selected'] and row['role'] in head and head[row['role']]==label['head']
  peer=siblings[0];assert rows[peer]['role']=='OBSERVE'
  pairs.append({'selected':idx,'head':label['head'],'sibling':peer,'sibling_head':20,'fact_sha256':label['fact_sha256']})
 pairs.sort(key=lambda x:x['selected'])
 out=io.BytesIO();offsets={'header':{},'rows':[],'pairs':[]}
 def write(fmt,*v):out.write(struct.pack('>'+fmt,*v))
 def txt(s):
  b=s.encode('ascii');assert 0<len(b)<=1024;write('i',len(b));out.write(b)
 out.write(b'HPSGPU01')
 metadata=['101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6',
  '936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929',sha(raw),
  pin(D/'experiment-r1/REFERENCE-REPLAY.private.json')['sha256'],pin(D/'experiment-r1/PLAN.private.json')['sha256'],
  '58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09']
 for v in metadata:txt(v)
 offsets['header']['dims']=out.tell();write('7i',32,316,71,28,28,len(episodes),len(rows))
 offsets['header']['tolerances']=out.tell();write('4d',policy['numeric_atol'],policy['numeric_rtol'],policy['support_threshold'],policy['minimum_sibling_ranking_margin'])
 for ep in episodes:txt(ep['id']);write('ii?',ep['first'],ep['rows'],ep['complete_original_success'])
 for idx,row in enumerate(rows):
  r=row['reference'];ep_index=next(i for i,ep in enumerate(episodes) if ep['id']==row['episode_id'])
  txt(row['row_commitment']);pos={}
  pos['ints']=out.tell();write('5i',ep_index,row['parent_index'],1 if row['kind']=='candidate' else 2,row['ordinal'],row['row_index'])
  pos['selected']=out.tell();write('?',row['legacy_selected'])
  pos['original_at']=out.tell();write('q',row['original_elapsed_ms'])
  pos['elapsed']=out.tell();write('d',row['elapsed'])
  pos['cursor']=out.tell();write('q',r['state_cursor']);write('d',r['state_physical_time']);write('i',r['receipt']);write('q',r['receipt_cursor'])
  for name,values in [('inputs32',row['inputs32']),('state316',r['state_values316']),('features71',r['features71']),
    ('original_output28',r['original_stem_output28']),('phone_output28',r['phone_output28'])]:
   assert len(values)=={'inputs32':32,'state316':316,'features71':71,'original_output28':28,'phone_output28':28}[name]
   assert all(math.isfinite(v) for v in values);pos[name]=out.tell();write(str(len(values))+'d',*values)
  offsets['rows'].append(pos)
 offsets['pair_count']=out.tell();write('i',len(pairs))
 for pair in pairs:
  offsets['pairs'].append(out.tell());write('4i',pair['selected'],pair['head'],pair['sibling'],pair['sibling_head']);txt(pair['fact_sha256'])
 payload=out.getvalue();assert len(payload)<262144
 artifact=O/'historical-phone-gpu-fixture.bin'
 with artifact.open('xb') as h:h.write(payload)
 save(O/'FIXTURE-OFFSETS.private.json',offsets)
 manifest={'schema':'hepta.phone-stem.gles-historical-fixture.v1','pass':True,'fixture':pin(artifact),
  'sources':[pin(D/'experiment-r1/events.private.bin'),pin(D/'experiment-r1/REFERENCE-REPLAY.private.json'),
   pin(D/'experiment-r1/PLAN.private.json'),pin(D/'EVALUATION-POLICY.json')],
  'model_sha256':metadata[0],'phone_head_sha256':metadata[1],'episode_count':3,'row_count':41,'original_events':source_events,
  'parent_indices_verified_against_original_F64_state_hashes':True,'original_elapsed_arithmetic_bit_exact':True,
  'candidate_rows':sum(x['kind']=='candidate' for x in rows),'receipt_rows':sum(x['kind']=='receipt' for x in rows),
  'complete_original_success_episodes':sum(x['complete_original_success'] for x in episodes),
  'primary_verified_holdout_pairs':pairs,'numeric_atol':3e-5,'numeric_rtol':3e-5,'support_threshold':0.5,'minimum_margin':0.1,
  'contains_original_UI_or_literal_note_text':False,'numeric_trace_remains_private':True,
  'states_are_teacher_forced_parent_graph':True,'business_adoption_allowed':False,'phone_calls':0,'model_calls':0,'weight_updates':0,
  'builder':pin(__file__)}
 save(O/'FIXTURE-MANIFEST.json',manifest)
 print(json.dumps({'pass':True,'fixture':pin(artifact),'manifest':pin(O/'FIXTURE-MANIFEST.json'),
  'rows':len(rows),'pairs':len(pairs)}),flush=True)
if __name__=='__main__':main()
