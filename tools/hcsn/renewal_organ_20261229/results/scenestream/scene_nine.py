"""Matched nine queries for a single fixed actor, while preserving all 25 for future use."""
import ctypes as C, json, shutil, subprocess, sys, tempfile
from collections import defaultdict, Counter
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from scene_stream import INPUT,checked,digest,measure,template,V,Codes,U32
from scene_inline import Stream,OFFSET

def run(src,roomlib,inpath):
    st=Stream(src,roomlib)
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        out=Path(d)/'nine.so'
        subprocess.run([shutil.which('gcc'),'-std=c11','-O3','-Wall','-Wextra','-Werror',
            '-fPIC','-shared','scene_nine.c','-o',str(out)],cwd=HERE,check=True)
        lib=C.CDLL(str(out))
        sha=digest(out.read_bytes())
    lib.nine.argtypes=[V,V,V,C.c_size_t,V]
    lib.nine_read.argtypes=[V,U32,V]
    stories={}
    for row in checked(inpath,INPUT).splitlines():
        record=json.loads(row)
        assert set(record)=={'story','question'}
        stories[tuple(record['story'])]=None
    cost=defaultdict(Counter)
    stats=Counter()
    q='Where was Mary before the bedroom?'
    for j,s in enumerate(stories):
        def reference():
            seq,ns,buf=template(st.old,s,q)
            y=(C.c_uint8*9)()
            assert lib.nine(st.f,st.w,buf,len(seq),y)==0
            return bytes(y),len(seq)
        def online():
            snapshot=st.scan(s)
            code=Codes.from_buffer(snapshot[0],OFFSET)[0]
            y=(C.c_uint8*9)()
            assert lib.nine_read(st.r,code,y)==0
            return bytes(y),code
        if j%2:
            a,n=measure(cost,'legacy_nine',reference)
            b,c=measure(cost,'inline_nine',online)
        else:
            b,c=measure(cost,'inline_nine',online)
            a,n=measure(cost,'legacy_nine',reference)
        assert a==b
        stats.update(dict(stories=1,queries=9,all_equal=9,nonempty=9-a.count(b'\0'),
                          template_rows=9*n,nontrivial=c>18,known=c!=0))
    return dict(input=INPUT,counts=stats,timing=cost,bridge_sha=sha,actor=1,
        files={k:digest((HERE/k).read_bytes())for k in ('scene_nine.py','scene_nine.c')})
if __name__=='__main__':
    print(json.dumps(run(*[Path(x).resolve()for x in sys.argv[1:]]),sort_keys=True,indent=1))
