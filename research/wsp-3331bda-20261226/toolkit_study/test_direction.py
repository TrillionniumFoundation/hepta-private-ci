from native_readback import verified,sha,HERE,FIRST,SECOND,NAMES
import unittest,json
class Test(unittest.TestCase):
    def test_four(self):
        d=json.loads(verified(HERE/'native-direction.json','343eabe92a5bd2392485354a16240792e17bf9b9444c461886ccc40999b679a5'))
        b=json.loads(verified(HERE/'tight.json',SECOND))
        assert (d['first'],d['second'])==(FIRST,SECOND)
        assert d['origin']['mode']=='native' and not d['active']
        assert d['source']==sha((HERE/'native_direction.py').read_bytes())
        assert d['reader']==sha((HERE/'native_readback.py').read_bytes())
        assert set(d['rows'])==set(NAMES)
        for k,v in d['rows'].items():
            a=v['receipt']
            saved=b['readouts'][k]
            assert v['restored'] and v['rejected']==['below','missing','tamper']
            assert a['proven_maximal'] and not a['following_within'] and a['within']
            assert saved['after']==a['candidate_sha256'] and saved['base']==a['base_sha256']
            assert a['words']==3670016 and a['denominator']==2**20
            for key,x in saved['certificate'].items():
                if key not in ['searches','relative_norm']:assert a[key]==x
            assert 2500*a['delta_squared']<=a['base_squared']<2500*a['following_squared']
            assert 2500*a['numerator']**2*a['raw_squared']<=a['base_squared']<<72
            assert 0<v['verify_ns']<v['search_ns']
    def test_control(self):
        for file,pin,model in [('report.json','8bf28bdd11a4583b32d5d76717257a6f05a00fb6da1faad7ba8a78e220371f94',FIRST),
                        ('report-tight.json','f8d72e36be62d8225b2e3ad99c539ae75f33160a6c7a490c5edd93e13185b250',SECOND)]:
            a=json.loads(verified(HERE/file,pin))
            assert a['restored'] and not a['activated'] and a['pin']==model
            m=a['metrics'];g=a['generation']
            assert m['aligned']==m['gradient'] and g['aligned']==g['gradient']
            for k in ['base',*NAMES]:
                edit=k in ('toolkit','aligned','gradient')
                for q,n,h in [('transfer',15,20),('stress',20,10)]:
                    assert m[k][q+'_positive']['exit']==n*int(edit)
                    assert not m[k][q+'_negative']['exit']
                    assert m[k][q+'_background']['digit']==h
            assert [g[k]['correct'] for k in ['base',*NAMES,'forced']]==[0,15,20,20,0,20]
            assert g['forced']['tokens']==80<g['aligned']['tokens']
            assert g['aligned']['tokens']==(107 if model==SECOND else 104)
            assert m['aligned']['transfer_negative']['same']==19
if __name__=='__main__':unittest.main()
