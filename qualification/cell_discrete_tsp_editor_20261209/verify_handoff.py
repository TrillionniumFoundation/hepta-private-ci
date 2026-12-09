"""Evaluate the post-development, pre-salt pathwise-equality statement on records only."""
import gzip,json,sys
from collections import Counter
from pathlib import Path
def read(p):return json.loads(gzip.decompress(Path(p).read_bytes()))
dev,confirm=map(read,sys.argv[1:])
tips=dev['frozen']['final']
groups=Counter()
def logical(v):
    tour=bytes(v['late_tour']).hex() if 'late_tour' in v else v['tour']
    return (v.get('late_L',v['L']),tour,v['cost'],v['events'])
for graph in confirm['rows']:
    line=tips[graph['lineage']];a=graph['outputs']['rec_all'];b=graph['outputs']['ancestry_all']
    same=line['recursive']==line['ancestor']
    if same:
        assert logical(a)==logical(b)
        groups['identical_editor_logical_exact']+=1
        groups['identical_editor_two_valid_endpoints']+=a['deadline_ok'] and b['deadline_ok']
    else:
        groups['different_editor']+=1
        groups['different_editor_distinct_proposal_transcripts']+=a['events']!=b['events']
        groups['different_editor_distinct_objective']+=a['L']!=b['L']
        groups['different_editor_better_objective']+=a['L']<b['L']
assert groups['identical_editor_logical_exact']==72 and groups['different_editor']==24
print(json.dumps(groups,sort_keys=True,indent=2))
