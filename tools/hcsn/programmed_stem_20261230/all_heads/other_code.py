"""Aggregate the outside-code subset after running census.py names and other_sources."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from strict import slice_data,summarize,digest
from collections import Counter
import json

def review(folder):
    keys=sorted(set((folder/'outside_code.list').read_text().splitlines())-
                set((folder/'broad_surface.list').read_text().splitlines()))
    assert len(keys)==122373
    rows=[slice_data(folder,'other_sources',i,len(keys[i:j]),keys[i:j]) for i,j in [(0,32500),(32500,len(keys))]]
    selected={}
    for path in sorted((folder/'records_other_sources').glob('*.tsv')):
        for line in path.read_text().splitlines():
            oid,n,s,u,h=line.split('\t')
            if 'hcsn' in h.split(','):selected[oid]='direct' in h.split(',')
    table=(folder/'paths.hex').read_bytes()
    assert digest(table)=='975e51ee08e882ebf871d41d4500192d8f1e982ab75d868f59f20dc4cc6d0b33'
    paths=Counter()
    frequent=Counter()
    for line in table.decode('ascii').splitlines():
        oid,root,name=line.split()
        if oid not in selected:continue
        representative=bytes.fromhex(name).decode('utf8','replace')
        paths[representative]+=1
        if selected[oid]:frequent[representative]+=1
    assert sum(paths.values())==len(selected) and sum(frequent.values())==sum(selected.values())
    return dict(parts=rows,summary=summarize(rows),representative_names=len(paths),
                top=paths.most_common(26),direct=frequent)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    print(json.dumps(review(Path(sys.argv[1])/'scan-graph'),sort_keys=True,indent=1))
