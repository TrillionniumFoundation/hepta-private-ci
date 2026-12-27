from native_readback import *
import unittest
class Test(unittest.TestCase):
    def test_actual(self):
        d=json.loads(verified(HERE/'readback.json','f8730432035fd1a1cbb3641a88a8caee96dcb044c0631aa3a7ce5765a2668ced'))
        x,y=[json.loads(verified(HERE/f,p)) for f,p in [('sealed.json',FIRST),('tight.json',SECOND)]]
        assert d['first']==FIRST and d['second']==SECOND and d['words']==3584*1024
        assert d['origin']['mode']=='native' and d['source']==sha((HERE/'native_readback.py').read_bytes())
        assert d['origin']['hia']['checks']==327695 and not d['activated']
        assert set(d['readbacks'])==set(NAMES)
        for key,rows in d['readbacks'].items():
            h=y['readouts'][key]
            assert [v['within'] for v in rows]==[False,True]
            for j,s in enumerate([x,y]):
                m=s['readouts'][key]
                v=rows[j]
                assert v['changed']==m['changed'] and v['digest']==m['after'] and m['base']==d['base']
                assert v['delta_squared']==(h['certificate']['delta_squared'] if j else h['old_delta_squared'])
                assert (v['delta_squared']*2500<=d['base_squared'])==bool(j)
                assert (v['delta_squared']/d['base_squared'])**.5==v['relative_norm']
if __name__=='__main__':unittest.main()
