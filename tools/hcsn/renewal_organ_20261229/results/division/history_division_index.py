"""Rank-only regression check. The separate ledger script also tests full cross-class membership."""
import json,ast,argparse,hashlib,collections
from pathlib import Path
def check(cond):
    if not cond:raise ValueError('rank/provenance')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def cumulative(index,numeric):
    # These are inert source expressions, never imported or evaluated as programs.
    t=ast.parse(index.read_text())
    selected=set(map(int,json.loads(numeric.read_text())['payload_rank_to_git_oid_and_bytes']))
    for a in t.body:
        if isinstance(a,ast.Assign)and any(isinstance(e,ast.Name)and e.id in ('P','PROBE','CAUSAL')for e in a.targets):
            for lo,hi in ast.literal_eval(a.value):selected.update(range(lo,hi+1))
    for e in ast.walk(t):
        if not isinstance(e,ast.DictComp)or ast.unparse(e.value)not in ('by[i]','known_p[i]'):continue
        x=e.generators[0].iter
        if ast.unparse(x)=='sorted(ranks)':continue
        if isinstance(x,(ast.List,ast.Tuple)):
            selected.update(ast.literal_eval(x))
        elif isinstance(x,ast.Call)and ast.unparse(x.func)=='range':
            selected.update(range(*(ast.literal_eval(v)for v in x.args)))
        elif ast.unparse(x)=='[828] + list(range(2951, 3007))':
            selected.add(828);selected.update(range(2951,3007))
        else:raise ValueError('unsupported previous rank source')
    return selected

def main():
    root=Path(__file__).resolve().parent
    p=argparse.ArgumentParser()
    p.add_argument('parent_index',type=Path)
    p.add_argument('parent_gaps',type=Path)
    p.add_argument('numeric109',type=Path)
    p.add_argument('--mapping',type=Path,default=root/'history_recovery_map.json')
    p.add_argument('--emit-full',type=Path,help='materialize full ledger replay source beside previous history files, without executing it')
    p.add_argument('--division',type=Path,default=root/'history_division_map.json')
    a=p.parse_args()
    check(sha(a.parent_index)=='8ccd091373ea41829e2973cc17b0193f544b74c701409ab5376fdc845afa94fc')
    check(sha(a.parent_gaps)=='309c11891e3df880965db457126938771f97c92523e7a90de4d5b0f6fdf315cd')
    check(sha(a.mapping)=='3549fae74fa2f0290fbb41466a26c4da5fff908e0b36b2eabdc28939db5eb7a4')
    known=cumulative(a.parent_index,a.numeric109)
    old=json.loads(a.parent_gaps.read_bytes())
    batch=json.loads(a.mapping.read_bytes())
    check(sha(a.division)=='088303b17a21c6758967d6c7f60c4baea515d78788d8c81a9dbbe80826b36f11')
    extras=json.loads(a.division.read_text())
    check(len(extras)==44 and not set(extras)&set(batch))
    batch.update(extras)
    ranks=sorted(int(k[1:])for k in batch)
    batch={'P'+str(i):batch['P'+str(i)]for i in ranks}
    bundle_sha=hashlib.sha256(json.dumps(batch,separators=(',',':')).encode()).hexdigest()
    check(len(known)==8618 and len(batch)==len(set(batch.values()))==244 and not set(ranks)&known)
    check(ranks==sorted(set(ranks))and all(k=='P'+str(i)for k,i in zip(batch,ranks)))
    check(old['inventory']==44762 and old['covered']==41132 and old['new_by_set']['P']==8607)
    # P9125, P9126, P9127 have .part0000... suffixes. The other 197 entries are .gz.
    q=collections.Counter(old['remaining_by_type'])
    q['P.archive_parts']-=3;q['P.gz']-=197
    q['P.other']-=8;q['P.gz']-=26;q['P.zip']-=10
    check(min(q.values())>=0 and sum(q.values())==3386)
    if a.emit_full:
        s=a.parent_index.read_text()
        check(s.count('    if a.inventory:')==1 and s.count('P=8607')==2)
        add=f"""    sample={{'P'+str(i):by[i]for i in {ranks}}}
    need(len(set(sample.values())-used)==244)
    need(sha(pack(sample))=='{bundle_sha}')
    used|=set(sample.values())
    rest_P-=200
    need(len(used)==41376 and len(used)+rest_P+rest_R+unranked==44762)
    if a.inventory:"""
        source=s.replace('    if a.inventory:',add).replace('P=8607','P=8851')
        ast.parse(source)
        with a.emit_full.open('x')as f:f.write(source)
    print(json.dumps(dict(parent_sha256=sha(a.parent_index),parent_covered=old['covered'],numeric_and_known_rank_references=len(known),
        rank_overlap=0,unique_additions=len(batch),batch_mapping_sha256=bundle_sha,projected_covered=41376,
        remaining=3386,unverified_R=752,unverified_P=1095,unranked=1539,remaining_by_type=dict(q),
        full_parent_ledger_checked_in_this_mode=False),sort_keys=True,indent=1))
if __name__=='__main__':main()
