"""Explicit NAC1/NAS1 profile and actual owned HIA execution, without fallback."""
from pathlib import Path
import struct
from ..numeric_belief_native_20261231.native_f32_patch_adapter import NativeProgram, identity

Q24,Q30,BIAS=1<<24,1<<30,8<<24


def config(rows,phase):
    if (type(rows) not in (list,tuple) or not 1<=len(rows)<=2047
            or type(phase) is not int or phase not in (0,1)
            or any(type(row) not in (list,tuple) for row in rows)):
        raise ValueError("bounded explicit integer matrix and binary phase required")
    n,d=len(rows),len(rows[0])
    if (not 2<=d<=128 or d%2 or any(len(row)!=d for row in rows)
            or any(type(x) is not int or not -BIAS<=x<=BIAS for row in rows for x in row)):
        raise ValueError("rectangular exact bounded Q24 integer coefficients required")
    return b"NAC1"+struct.pack("<III",d,n,phase)+b"".join(struct.pack("<I",x+BIAS) for row in rows for x in row)


def state(words,rows,cursor=0,fill=0xa5):
    return b"NAS1"+struct.pack("<III",len(words),rows,cursor)+struct.pack("<"+"I"*len(words),*words)+bytes([fill])*(8*rows+4)


def reference(c,s):
    if len(c)<16 or len(s)<16:return 10,s
    d,n,phase=struct.unpack_from("<III",c,4)
    sd,sn,cursor=struct.unpack_from("<III",s,4)
    if (c[:4]!=b"NAC1" or s[:4]!=b"NAS1" or d!=sd or n!=sn
            or not 2<=d<=128 or d%2 or not 1<=n<=2047
            or len(c)!=16+4*d*n or len(s)!=20+4*d+8*n):return 10,s
    if not ((phase==0 and cursor==0) or (phase==1 and cursor>0)):return 12,s
    words=struct.unpack_from("<"+"I"*d,s,16)
    if any(x>Q30 for x in words) or not Q30-d<sum(words)<=Q30:return 11,s
    coefficients=struct.unpack_from("<"+"I"*(d*n),c,16)
    if any(x>2*BIAS for x in coefficients):return 11,s
    scores=[sum(x*y for x,y in zip(coefficients[r*d:(r+1)*d],words)) for r in range(n)]
    assert max(scores)<=1<<58
    winner=max(range(n),key=lambda i:scores[i])
    return 0,s[:16+4*d]+struct.pack("<"+"Q"*n,*scores)+struct.pack("<I",winner)


class NativeAlpha(NativeProgram):
    def __init__(self,hepta_root,workdir):
        c=config([[Q24,0],[0,Q24]],0)
        s=state([Q30//4,3*Q30//4],2)
        wrong=config([[Q24,0],[0,Q24]],1)
        cases=[{"function":"ndu_alpha_q30","arguments":[{"bytes_hex":cc.hex()},{"bytes_hex":ss.hex()}],
                "expected":{"status":"returned","values":[code]}}
               for cc,ss,code in ((c,s,0),(wrong,s,12),(c,s[:-1],10))]
        source=Path(__file__).with_name("ndu_alpha_q30.hepta").read_bytes()
        self.calls=[]
        super().__init__(hepta_root,workdir,"ndu_alpha_q30",source,cases,1048576)

    def query(self,c,s,request_key=None):
        code,output,result=self.run(c,s,(),request_key)
        self.calls.append(dict(config=identity(c),before=identity(s),after=identity(output),status=code,
            request_key=request_key or self.function+"/"+str(self.sequence),native_receipt=result))
        return code,output,result
