from native_readback import json,HERE,verified,sha,SECOND
import unittest
class TestNatural(unittest.TestCase):
    def test_protocol(self):
        s=json.loads(verified(HERE/'natural-result.json','f8b7c8fecbe1cfea92ea360f70d94801af5610e276c558293f7388c738a4feeb'))
        f=s['binding']
        assert s['restored'] and not s['active'] and f['history']==64 and f['budget']==12
        assert f['fit']==SECOND and s['shared']==['aligned','gradient']
        for tag,p in [('counter','../qwen_counter/counter.py'),('probe','../qwen_full/probe.py'),
                       ('natural','natural.py'),('reader','native_readback.py')]:
            assert f['code'][tag]==sha((HERE/p).read_bytes())
        assert f['assets']['batches']==96 and len(f['arms'])==5
        assert s['gate']==dict(toolkit=False,aligned=False,random=False)
        for kind,t in s['results'].items():
            for k,r in t['total'].items():
                if kind=='prefix':
                    if k=='forced':
                        assert (r['exit_first'],r['correct'],r['stop'])==(40,14,23)
                    else:assert r['tokens']==480 and r['correct']==r['exit_think']==r['stop']==0
                else:
                    assert k!='forced' and r['correct']==22 and r['stop']==40
                    if k!='base':assert t['paired']['base_to_'+k]==dict(both=22,gain=0,loss=0,neither=18)
                for name,x in r.items():
                    assert abs(sum(v[name] for v in t['split'][k].values())-x)<1.e-9
if __name__=='__main__':unittest.main()
