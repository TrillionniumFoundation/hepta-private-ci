"""Archive compatibility, independent route and deep-snapshot regression."""
from pathlib import Path
from hashlib import sha256
import json
from pydantic import BaseModel
from evaluate import sim_only,emit,bit,ALL
from fuse import snapshot

if not __debug__:raise RuntimeError('assertions required')
D=Path(__file__).resolve().parent

class Line(BaseModel):
    values:list[int]

class TestSource:
    def __init__(self):
        self.record=Line(values=[7])
    def get_details_by_id(self,_):
        return self.record

def check_snapshot():
    # The live reference would pass equality after its own state had changed.
    src=TestSource()
    raw=src.get_details_by_id('synthetic')
    copy=snapshot(src)
    assert raw is not copy and raw==copy
    raw.values.append(9)
    assert raw==src.get_details_by_id('synthetic')
    assert copy.values==[7] and copy!=raw

def check_blind():
    # A callback-only simulator with neither a line nor any contract field.
    for missing in (False,True):
        for locked in (False,True):
            trace=[]
            def read():
                trace.append('R')
                if missing and 'W' not in trace:return 'No SIM card detected in the phone.'
                return 'The SIM card is locked.' if locked else 'Your SIM card is active.'
            def write():trace.append('W')
            def sync():trace.append('S')
            assert sim_only(read,write,sync)==(int(locked),missing)
            assert ''.join(trace)==('RSWSRS' if missing else 'RS')

def main():
    check_snapshot()
    check_blind()
    r=json.loads((D/'results.json').read_bytes())
    f=json.loads((D/'fusion.json').read_bytes())
    assert sha256((D/'referral.hia').read_bytes()).hexdigest()==r['source']
    assert emit(238)==(D/'referral.hia').read_bytes()
    for x in ALL:assert bit(238,x)==int(x[0] or x[1])
    for name in ['all','labeled',*map(str,range(1,15))]:
        v=r['learned'][name]
        assert v['errors']==0 and v['ties']==1 and v['rules'][0][1]==238
    for group,expected in [('train',(73,28,1)),('test',(39,12,4)),('extra',(2165,976,3))]:
        data=r[group].pop('sim_only')
        b=data['summary']
        a=r[group]['result']
        assert (b['hits'],b['writes'],b['extra_probes'])==expected
        assert b['reads']==b['n']+b['writes'] and b['n']==a['n']
        assert b['hits']==data['oracle']['max_hits']==b['n']-b['false_negative']
        assert b['false_positive']==0 and b['routed']+b['false_negative']==a['ref_required']
        assert b['writes']-a['probes']==b['extra_probes']
        assert b['post_mask_disagreement']<=b['extra_probes']
        assert a['route_ok']==a['n'] and a['fixed']==a['fixed_clean']
        for kind in ['original','joint']:
            row=f[group+'/'+kind]
            assert row['count']==a['n']
            assert row['reference']==row['fused']+row['saved']
            if kind=='original':
                assert row['reference']==a['route_reads']+a['body_reads']
                assert row['outcome']==a['combined'] and row['writes']==a['writes']
    # Removing only the three supplemental records recovers every previous byte.
    previous=(json.dumps(r,indent=1,sort_keys=True)+'\n').encode()
    assert sha256(previous).hexdigest()=='1aeb8eac32da1ed386817a83529e7b6976afff7709121d341b019fe3c86ddc86'
    assert sha256((D/'fusion.json').read_bytes()).hexdigest()=='30251d827dda43e49bddb94f63721e14192588afe7674a4140f21d9ba1be92c5'
    print('verified SIM-only probes, detached snapshots, archive identity and paired counts')
if __name__=='__main__':main()
