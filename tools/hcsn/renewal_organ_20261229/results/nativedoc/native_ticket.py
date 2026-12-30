"""Exhaustively test an external 8-bit selector witness without exporting any data."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from native_dual import *
from document_app import route,PRIOR
def test(dep):
    with tempfile.TemporaryDirectory(dir=ROOT)as tmp:
        path=Path(tmp);kernel=build((ROOT/'route.hepta').read_text(),'route',dep,path)
        fn=function(path/'route.so','route')
        accepted=rejected=simultaneous=0;items=tuple(range(1,17))
        for intended in range(256):
            for actual in range(256):
                s=actual%16+1;t=actual//16+1
                result=route(fn,(s,16,t,48),intended==16*(t-1)+s-1,items,PRIOR)
                if actual==intended:
                    assert result is not None and result[:3]==(s,(t-1)%4,(t-1)//4)
                    accepted+=1
                else:
                    assert result is None;rejected+=1
            other=(intended+1)%256
            # Same incorrect selection reaches both the external ticket and the memory.
            v=route(fn,(other%16+1,16,other//16+1,48),True,items,PRIOR)
            assert v is not None and (v[2]*4+v[1])*16+v[0]-1!=intended;simultaneous+=1
        return dict(identity=kernel,matched=accepted,single_mismatch_rejected=rejected,
             shared_input_error_wrongly_accepted=simultaneous,warning='External witness is only useful if separately sourced.')
if __name__=='__main__':print(json.dumps(test(sys.argv[1]),sort_keys=True))
