"""Reconstruct the codex-rs Git tree and a symbol inventory without unpacking the tar."""
from pathlib import Path
import sys,json
WORDS=['AgentdIntelligenceInvocationProviderV1','with_intelligence_invocation_provider',
       'run_intelligence_with_durable_learning','submit_parameter_plasticity_v1',
       'AgentdCanonicalObjectiveMaterialV1','with_published_committed_intelligence_v1',
       'AgentdSelectedEvaluationPortV1','AgentdCommittedRunV1','NativeIntelligenceRunBinding',
       'propose_cell_update','ObjectiveSourceEnvelopeV1','LearningIterationCoordinatorV1',
       'CellParameterBundleOwnerV1','CellRoleV1','HeptaStem','Hcsn','HCSN']

import tarfile,hashlib
from collections import defaultdict
pin='f8348ee430fcb6ec201c673b10bda82125c4d060'
expected='988eb1a313a13eaaa1aa07795ce6cccf3aa414ae'
def git(kind,b):return hashlib.sha1(kind+b' %d\0'%len(b)+b).digest()
tree=defaultdict(dict)
paths=[]
locations={k:[] for k in WORDS}
rs=0
with tarfile.open(Path(sys.argv[1]),'r|gz') as tf:
 for m in tf:
  p=m.name.partition('/')[2]
  if p>'codex-rs0':break
  if not m.name.partition('/')[0].endswith(pin) or m.size>=32<<20:raise ValueError('entry')
  if not p.startswith('codex-rs/') or m.isdir():continue
  assert m.issym() or m.isfile()
  payload=m.linkname.encode() if m.issym() else tf.extractfile(m).read()
  if p.endswith('.rs'):
   rs+=1
   for key in WORDS:
    if key.encode() in payload:
     locations[key].append([p,[i for i,line in enumerate(payload.splitlines(),1) if key.encode() in line]])
  mode=b'120000' if m.issym() else b'100755' if m.mode&0o111 else b'100644'
  h=git(b'blob',payload)
  d,_,n=p.rpartition('/')
  assert n not in tree[d]
  tree[d][n]=(mode,h)
  paths.append('%s\t%d\t%s\n'%(h.hex(),len(payload),p))
  while d!='codex-rs':
   d,_,n=d.rpartition('/')
   tree[d][n]=(b'40000',None)
def tree_hash(d):
 rows=tree[d]
 result=[]
 for name in sorted(rows,key=lambda s:(s+('/' if rows[s][1] is None else '')).encode()):
  mode,h=rows[name]
  if h is None:h=tree_hash(d+'/'+name)
  result.append(mode+b' '+name.encode()+b'\0'+h)
 return git(b'tree',b''.join(result))

actual=tree_hash('codex-rs').hex()
if actual!=expected or len(paths)!=10453 or rs!=6663:raise ValueError('subtree')
print(json.dumps(dict(commit=pin,subtree=actual,folders=len(tree),paths=len(paths),rust=rs,
                       sorted_paths_sha256=hashlib.sha256(''.join(sorted(paths)).encode()).hexdigest(),
                       locations={key:sorted(records) for key,records in locations.items()}),
                 indent=2,sort_keys=True))
