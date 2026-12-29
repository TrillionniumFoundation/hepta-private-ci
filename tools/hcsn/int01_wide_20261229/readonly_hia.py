"""Native HIA verification of the read-only correction against direct physical PRED."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import tempfile
from readonly import Q,OUT,need,sha,local,canonical,coefficients,read_only,trunc,arithmetic

SOURCE=Path(__file__).with_name('readonly.hepta')
IMPLEMENTATION='d9893c53210a4530a9610828b8793ce8aa29638a6f9d29c4e0ff4fd2c07e8437'
ARTIFACT='60b51d57e4d567653fbe647c383f10c0019bb1431ac4a6d5a698d8592814fea8'


class Native:
    def __init__(self,folder):
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_core_api import build_core
        src=SOURCE.read_bytes()
        path=folder/'projection.so'
        b=build_core(assemble_program(src),path,backend='native',kind='shared',
                     foreign_buffer_exports=(('pred_readonly',65536),))
        need(b['ok'] and b['implementation_sha256']==IMPLEMENTATION and
             b['artifact_sha256']==sha(path.read_bytes())==ARTIFACT,'pinned CPU object')
        self.record={k:b[k] for k in ('profile','target','core_sha256','implementation_sha256',
                                      'artifact_sha256','artifact_bytes','machine_text_bytes')}
        self.record['source_sha256']=sha(src)
        self.lib=ct.CDLL(str(path))
        self.fn=self.lib.pred_readonly
        self.fn.argtypes=(ct.c_void_p,ct.c_uint64)*3
        self.fn.restype=ct.c_uint64

    def run(self,state,h):
        a,d,plus,minus,c=state
        n=len(a)
        need(n in (1024,2048,2560) and n==len(h)==len(d) and 2*c-Q//2==11184810,'row')
        values=list(map(int,h))
        need(max(map(abs,values))<=8*Q,'feature range')
        u=sum(v*x for v,x in zip(a,values))+Q*Q//2
        need(abs(u)+8*Q*n+11184810*Q<2**63,'signed budget')
        # Signed residuals are encoded as aligned byte offsets with a one-bit sign.
        slots=[8*(i+1)+(v<0) for i,v in enumerate(d) if v]
        terms=(ct.c_uint64*len(slots))(*slots)
        src=(ct.c_int64*(n+1))(u,*values)
        result=(ct.c_int64*3)()
        code=self.fn(src,ct.sizeof(src),terms,ct.sizeof(terms),result,ct.sizeof(result))
        need(code==0,'native status')
        return [u,*result]


def read(p):
    return json.loads(p.read_bytes())


def test(native,repo,assets,label):
    ref,attr,ints=[read(OUT/f'{prefix}_{label}.json') for prefix in ['SWEEP','ATTR','READ']]
    arithmetic(ints,ref,attr)
    state=None
    real=[]
    edge=[]
    def observe(i,parent,child,h,selected,readouts):
        nonlocal state
        if state is None:
            state=coefficients(parent)
            need(state[1]==ints['ternary'],'compiled coefficients')
            for amplitude in [-8*Q,-Q,-1,0,1,Q,8*Q]:
                for alternate in (False,True):
                    vector=[amplitude*(-1 if j%2 and alternate else 1) for j in range(len(h))]
                    control=read_only(state,vector)
                    x=native.run(state,vector)
                    need(x==control+[trunc(control[2],Q)],'signed edge')
                    edge.append(x)
        data=native.run(state,h)
        actual=readouts(child,h)[0][8]
        need(data==ints['numerators'][i]+[actual] and data[-1]==attr['pred_first_q24'][i][1],
             'HIA projection')
        real.append(data)
    scanned=local(repo,assets,ref['size'],tile=32,observer=observe)
    need(scanned['records']==ref['records'],'actual hidden vectors')
    return dict(native_calls=len(real),native_signed_checks=len(edge),native_result_sha256=sha(canonical(real)),
                signed_result_sha256=sha(canonical(edge)),matching_scores=len(real),profile=ref['size'])


def verify(data):
    b=data['build']
    need(b['implementation_sha256']==IMPLEMENTATION and b['source_sha256']==sha(SOURCE.read_bytes())
         and b['artifact_sha256']==ARTIFACT and not data['rust_owner'] and not data['model_write'],'native identity')
    labels=['SMALL','HALF','ONE']
    need(set(data['observed'])==set(labels),'all scales')
    for label in labels:
        rec=data['observed'][label]
        ints=read(OUT/f'READ_{label}.json')
        r=[a+[b[1]] for a,b in zip(ints['numerators'],read(OUT/f'ATTR_{label}.json')['pred_first_q24'])]
        need(rec['native_calls']==rec['matching_scores']==len(r)==32 and rec['native_signed_checks']==14
             and rec['profile']==ints['size'] and rec['native_result_sha256']==sha(canonical(r)),'native coverage')
    return dict(native_checkpoints=3,matched_scores=96,signed_checks=42,rust_owner=False,model_write=False)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('assets',type=Path)
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        compiler=Native(Path(directory).resolve())
        observed={name:test(compiler,a.repo,a.assets,name) for name in ['SMALL','HALF','ONE']}
        report=dict(build=compiler.record,observed=observed,rust_owner=False,model_write=False)
        verify(report)
        print(json.dumps(report,indent=2))
