"""Recheck arithmetic, independent task bindings, three matrix digests, and the two receipts."""
from pathlib import Path
import hashlib,json,sys
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D))
from bundle import source
def sha(d):return hashlib.sha256(d).hexdigest()
def lines(nums):return ''.join(i+'\n' for i in nums).encode()
def check():
    m=json.loads((D/'CASES.json').read_bytes())
    out=json.loads((D/'OBSERVED.json').read_bytes())
    target=[row[-1] for row in m['cases']]
    result={}
    for name,key in (('android','10'),('office','05')):
        r=out[name]
        assert r['tier']==key and r['clean'] and r['action']['ok']
        act=r['action']
        old,new=m[key+'_1'],m[key+'_2']
        assert r['trace']==new['controller']
        assert r['first']==old['match']==11 and r['repaired']==new['match']==16
        for a,b in zip(r['scores'],new['model'],strict=True):
            assert a['index']==b['index'] and a['tensor']==b['tensor'] and a['decoded']==b['decoded']
            assert a['score_min']>.90
        for proposal,truth in zip(new['steps'],m['cases'],strict=True):
            assert proposal==truth[:3]
            a,op,b,c=truth
            x,y,z=map(int,(a,b,c))
            assert {'+':x+y==z,'-':x-y==z,'*':x*y==z,'/':y!=0 and x==y*z}[op]
        if name=='android':
            assert target==act['results'] and sha(lines(sorted(target,key=int)))==act['sorted_digest']
            assert act['target']=='Droidloom' and not act['external_app_ui']
        else:
            assert target==act['calc_results']==act['xedit_results']
            assert sha(lines(target))==act['xedit_digest'] and act['cleanup'] and act['private_display']
        result[name]=dict(measured=len(target),source=sha(source(key,name=='office').encode()),
                missing_before=old['steps'].count(None),wrong_before=len(target)-old['steps'].count(None)-old['match'],
                hia_numbers=sha(lines(target)),independent_operator_checks=len(target))
    return result
if __name__=='__main__':
    if not __debug__:raise RuntimeError
    print(json.dumps(check(),indent=1,sort_keys=True))
