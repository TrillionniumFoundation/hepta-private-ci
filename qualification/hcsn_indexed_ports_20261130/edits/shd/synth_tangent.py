import glob
import json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import sys
root=Path(sys.argv[1])
for pre in ('tplus','coupon'):
    records={p.stem:json.loads(p.read_text()) for p in root.glob(pre+'_*.json') if p.name not in (pre+'_summary.json',)}
    (root/(pre+'_summary.json')).write_text(json.dumps(records,indent=2)+'\n')
    groups={'prices':[],'moments':[],'shared':[]} if pre=='tplus' else {'native':[],'geometry':[],'price_only':[],'wall_only':[]}
    for p in sorted(root.glob(pre+'_*')):
        if not p.is_file() or p.suffix not in ('.json','.npz','.zip') or p.name.endswith('evidence.zip') or p.name.endswith('summary.json'):continue
        group=next((k for k in groups if k in p.name), 'shared')
        groups[group].append(p)
    for key,files in groups.items():
        with ZipFile(root/(pre+'_'+key+'_evidence.zip'),'w',ZIP_DEFLATED) as z:
            for p in files:z.write(p,p.name)
