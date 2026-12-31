"""Post-reparameterization and pre-edit references use separate receipts."""
from pathlib import Path
from fractions import Fraction as F
import json,hashlib,sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import r6_cmp as c
import r6_h as h
import r6_preserve as p
import r6_joint as j
from r5_ewma import swap
import r4_exact as r
RAW={'fast':[33750520,1000000000,1001776,14990160,0,0,0,6211446],
     'ewma':[33800000,1000000000,1020123,5600000,0,0,0,10700000]}
def main():
    if not __debug__:raise RuntimeError('assertions required')
    out={}
    for name,old,new in p.cases():
        X=h.data(new,10)
        g=c.write(X,RAW[name]);w=bytes.fromhex(g['u8_hex'])
        scores=g['profile']['quality']
        print(name,g['profile'],file=sys.stderr,flush=True)
        assert scores[0]['absolute'][0]>=810000000
        assert min(z['net'][0]for z in scores[1:])>0
        assert max(z['conditional'][1]for z in scores)<=10000000
        status=j.status(old,new,5)
        extra={}
        for law in r.LAWS:
            rec=j.mass(law,status,5)
            extra[law[0]]=j.stats(rec,law[1],w)
        assert extra['forced']['net'][1]<0
        out[name]=dict(post_change=g,against_original=extra)
    out['frozen_hcsn_ceiling']=c.ceiling(c.t.compute(None,10),c.H)
    assert min(out[k]['post_change']['profile']['quality'][1]['absolute'][0]for k in ('fast','ewma'))>out['frozen_hcsn_ceiling']['upper']
    return out
if __name__=='__main__':print(json.dumps(main(),indent=1,sort_keys=True))
