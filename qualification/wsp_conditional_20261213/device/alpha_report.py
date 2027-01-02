"""Aggregate cell sweeps without exporting individual times, weights, or prices."""
import json,sys
from pathlib import Path
src=json.loads(Path(sys.argv[1]).read_bytes())
out={}
for method,z in src.items():
 assert len(z['rows'])==83
 out[method]={'best':z['best']}
 for s in ['C','BC','F']:
  rows=[r[s]for r in z['rows']]
  val={k:sum(a[k]for a in rows)for k in ['tested','complete','passing','two']}
  if s!='BC':val['paths_summed_by_model']=sum(a['distinct']for a in rows)
  val.update(min_spacing=min(a['spacing']for a in rows),num_with_success=sum(a['passing']>0 for a in rows))
  assert max(r['best']for r in rows)==z['best'][s]['best']
  out[method][s]=val
Path(sys.argv[2]).write_text(json.dumps(out,indent=2)+'\n')
