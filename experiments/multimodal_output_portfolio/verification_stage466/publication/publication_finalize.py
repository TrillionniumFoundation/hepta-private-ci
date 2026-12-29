"""Immutable Git-object publication grouping shared by research checkpoints."""
from pathlib import Path
import json
import build_stage448 as h

def finalize(stage,prior,prefixes,now,known_extra=()):
 b=Path(__file__).resolve().parent;s=b/f'root_stage{stage}'
 known=set(known_extra)
 for n in range(445,stage):
  p=b/f'root_stage{n}/PUBLICATION_STATE.json'
  if p.exists():known.update(x['git_blob_sha'] for x in json.loads(p.read_text())['files'].values())
 large,seen,groups,group,size=[],set(),[],[],0
 for path,item in sorted(h.mapping.items()):
  if item['git_blob_sha'] in known:
   entry={'path':path,'mode':'100644','type':'blob','sha':item['git_blob_sha']}
  elif item['encoding']=='base64' or item['bytes']>100000:
   if item['git_blob_sha'] not in seen:large.append({'path':path,**item});seen.add(item['git_blob_sha'])
   entry={'path':path,'mode':'100644','type':'blob','sha':item['git_blob_sha']}
  else:entry={'path':path,'mode':'100644','type':'blob','content':Path(item['local']).read_bytes().decode('utf-8')}
  n=len(json.dumps(entry).encode())
  if group and (size+n>160000 or len(group)>=80):groups.append(group);group,size=[],0
  group.append(entry);size+=n
 if group:groups.append(group)
 for i,rows in enumerate(groups):(s/f'GROUP_{i:02d}.json').write_bytes(h.enc(rows))
 state={'parent':prior['commit'],'parent_tree':prior['tree'],'prefixes':prefixes,
  'expected_subtrees':{k:h.subtree(p) for k,p in prefixes.items()},'files':h.mapping,'large':large,
  'group_count':len(groups),'groups_completed':0,'blobs_created':[],'tree':prior['tree'],'commit':None,
  'branch_updated':False,'recorded_at_utc':now}
 (s/'PUBLICATION_STATE.json').write_bytes(h.enc(state))
 print(json.dumps({'files':len(h.mapping),'bytes':sum(x['bytes'] for x in h.mapping.values()),
  'large':[(x['path'],x['bytes']) for x in large],'groups':len(groups),'subtrees':state['expected_subtrees']}))
