from pathlib import Path
import json,hashlib,zlib,base64,re
p=Path(__file__).resolve().parent
def ck(b,why='evidence'):
 if not b:raise ValueError(why)
def raw(n):return (p/n).read_bytes()
def load(n):return json.loads(raw(n+'.json'))
def pin(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(b'blob '+str(len(b)).encode()+bytes(1)+b).hexdigest()
def main():
 pub=load('pair322-published')
 verify=load('pair322-review')
 ck(pub['dest']==pub['after']==load('ci')['commit_sha']and pub['tree']==load('ci')['tree'])
 ck(pub['parent']=='55913abad490ee53ff0a605a04d07f5d2e7dec27' and verify['exit']==0 and 'verified '+pub['dest']+' '+pub['tree']in verify['output'])
 r=load('rog-s322offline-succeeded')
 y=load('rog-s322seal-succeeded')
 ck(r['exit']==y['exit']==0 and 'terminal 0 '+pub['tree'] in r['output'])
 b=raw('322.zb64')
 ck(pin(b)in y['output'])
 d=json.loads(zlib.decompress(base64.b64decode(b,validate=True)))['322']
 [(name,h)]=pub['files']
 source=d['rs46_loopback_matrix.rs'].encode()
 ck(blob(source)==h and 'formatted '+name+' '+h+' '+pin(source)in r['output'])
 ck('first-lint 0 'in r['output'] and 'first-format 0 'in r['output']and 'staged-first 0 'in r['output'])
 for line in d['calls'].splitlines():
  item=json.loads(line)
  text=d[item['log']]
  ck(item['rc']==0 and item['sha256']in r['output'])
  if '<HOME>'not in text:ck(item['sha256']==pin(text.encode()))
 attempts=list(map(json.loads,d['attempts'].splitlines()))
 ck(len(attempts)==2 and len({a['sha256']for a in attempts})==1)
 for a in attempts:
  out=d[a['file']].encode()
  ck(pin(out)==a['output_sha256']in r['output'] and a['rc']==0 and len(out)==a['bytes'])
  ck(a['sha256']in r['output']and b'test result: ok. 1 passed;'in out)
 ck('RS46_SNAPSHOT manifest_only=0 partial=1 complete=4 retained=1 budget=1428'in d['first-test-1.log'])
 body=d['first-test-0.log']
 def labels(m):return [json.loads(l.split('RS46_'+m+' ')[1]) for l in body.splitlines() if 'RS46_'+m+' ' in l]
 stage,sel,ready,sw,reads=map(labels,['STAGE','SELECT','READY','SWITCH','LOOPBACK'])
 ck(len(stage)==30 and len(sel)==len(ready)==10 and len(sw)==len(reads)==18)
 kids={r['pid']for r in stage}
 ck(len(kids)==30 and len({r['pid']for r in sel})==1 and sel[0]['pid']not in kids)
 releases={};payloads={};codes={};masks=[0,1,5,21,53]
 at=nt=ct=0
 for edits in ([0,1,0],[0,1,2]):
  seen=set();rows=0;last=None
  for i in [0,1,2,1,0]:
   gen,edit=i+2,edits[i];first=edit not in seen;seen.add(edit)
   now=sel[nt]
   ck((now['current'],now['edits'],now['first'],now['previous'])==(gen,edits,first,last))
   release=releases.setdefault((gen,edit),now['release'])
   payload=payloads.setdefault(edit,now['payload'])
   ck(release==now['release'] and payload==now['payload'])
   for phase in (range(5) if first else [4]):
    x=stage[at];at+=1
    ck((x['phase'],x['generation'],x['edit'],x['prior'],x['before'],x['after'])==(phase,gen,edit,rows,masks[phase],masks[min(4,phase+1)]))
    rows+=int(phase<4)
    ck(x['rows']==rows and x['release']==release and x['payload']==payload)
   ck(rows==now['rows']==4*len(seen))
   def view(x,k):
    e=edits[k-2]
    ck((x['generation'],x['edit'],x['root_offline'],x['stored_rows'],x['cache_before'])==(k,e,True,rows,53))
    ck(x['model_release']==releases[k,e]and x['source_sha256']==payloads[e])
    ck((x['codeword'],x['manifest'])==codes.setdefault(e,(x['codeword'],x['manifest'])))
   view(ready[nt],gen);nt+=1
   for k in ([last,gen] if last else [gen]):
    view(sw[ct],k)
    b=reads[ct];ct+=1
    ck(b['source_sha256']==payloads[edits[k-2]]and b['source_bytes']==1101 and b['values_read']==257 and b['tcv2_reopened'])
    ck(b['connections']==b['application_bytes_calculated']==b['distinct_data_listeners']==0)
    ck(b['local_crs1_bytes']==b['repair_input_bytes']==1428 and b['cached_mask']==53)
   last=gen
 ck(len(set(releases.values()))==4 and len(set(payloads.values()))==len(set(codes.values()))==3)
 return dict(source=pub['dest'],child_processes=at,reader_processes=1,verified_publications=nt,old_handle_checks=8,pre_publish_row_steps=20,old_selector_reads_during_staging=12,distinct_release_ids=4,distinct_payloads=3,offline_rounds_in_parent=ct,offline_rounds_in_children=nt,parent_input_bytes=sum(x['local_crs1_bytes']for x in reads),rows_after_each_selection=[x['rows']for x in sel],operators=1,production=False)
if __name__=='__main__':
 result=main()
 if(p/'result.json').exists():ck(load('result')==result)
 print(json.dumps(result,sort_keys=True,indent=2))
