"""Independent legacy 481/482 versus one-pass 32-bit state, including sparse and one-query timings."""
import ctypes as C, json, os, shutil, subprocess, sys, tempfile
from collections import Counter, defaultdict
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from scene_stream import (SOURCE,ROOM,INPUT,PRED,CHILD,checked,digest,group,template,substitute,
                          measure,V,State,Codes,Order,COUNT,U64)
def bind():
    flags=['-std=c11','-O3','-ffp-contract=off','-Wall','-Wextra','-Werror','-fPIC','-shared']
    cc=shutil.which('gcc')
    with tempfile.TemporaryDirectory(dir=HERE)as d:
        out=Path(d)/'legacy.so'
        subprocess.run([cc,*flags,'scene_legacy.c','-o',str(out)],check=True,cwd=HERE)
        lib=C.CDLL(str(out))
        sha=digest(out.read_bytes())
    for name,args in [('scan',[V]*4+[C.c_size_t]+[V]*4),('sparse',[V]*4),
                      ('legacy',[V]*3+[C.c_size_t]+[V]*2)]:
        fn=getattr(lib,name)
        fn.argtypes=args
        fn.restype=C.c_int
    return lib,sha
def run(src,roomlib,inpath):
    if not __debug__ or sys.byteorder!='little' or C.sizeof(V)!=8:raise RuntimeError('require native little-endian 64-bit, no -O')
    os.environ['TMPDIR']=tempfile.tempdir=str(HERE)
    for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[key]='1'
    for path,files in ((src,SOURCE),(roomlib,ROOM)):
        for name,sig in files.items():checked(path/name,sig)
    sys.path[:0]=[str(src),str(roomlib)]
    from story_scene import Scene
    from story_cell import ident,text,TOKENS,ROOMS,ALT
    from story_organ import set_up,seal
    from room_native import Kernel
    rows=[json.loads(x)for x in checked(inpath,INPUT).splitlines()]
    assert len(rows)==20000 and all(set(row)=={'question','story'} for row in rows)
    stories=defaultdict(list)
    for i,row in enumerate(rows):stories[tuple(row['story'])].append(i)
    model=set_up(src/'story_field.json',src/'lexical_head.json',src/'eventfield.b64')['main']
    assert seal(model.w)==CHILD
    scene=Scene(model.w,model.eng,model.codebook,False)
    lib,sha=bind()
    native=Kernel(roomlib/'build0'/'room9.so')
    f=C.cast(model.eng.fn,V)
    r=C.cast(native.fn['fast32'],V)
    w=scene.field
    assert len(w)==64 and scene.live['second']
    def question(a,b):return 'Where was '+TOKENS[a]+' before the '+ROOMS[b-1]+'?'
    canonical=question(1,1)
    cost=defaultdict(Counter)
    stats=Counter()
    answers=[None]*len(rows)
    for j,(story,indices) in enumerate(stories.items()):
        s,ns,buf=measure(cost,'encode_neutral',template,scene,story,'')
        z,ids,order,st=State(),Codes(),Order(),COUNT()
        assert measure(cost,'scan_neutral',lib.scan,f,r,w,buf,len(s),z,ids,order,st)==0
        # Original questions demand one history entry at most. Do not materialize all 225.
        def read(q):
            u=text(q)
            tag=group(u)
            if not s:return ''
            if tag=='past':
                a,b=[ident(x) for x in u.split()if ident(x)]
                c=ids[a-1]
                c1,y=native.step('fast32',c,10,b-25)
                assert c==c1
                return TOKENS[25+y] if y else ''
            if tag=='list':
                a=next(ident(x)for x in u.split()if ident(x))
                wq=State.from_buffer_copy(z)
                for k in range(4):
                    t=order[4*(a-1)+k]
                    wq[3*(488+k)]=int(t>0)
                    wq[3*(488+k)+2]=t
                return scene.decode(q,wq,ns)
            return scene.decode(q,z,ns)
        for i in indices:
            answers[i]=measure(cost,'decode_one',read,rows[i]['question'])
        ex=(C.c_uint8*250)()
        count=U64()
        assert measure(cost,'expand_sparse',lib.sparse,r,ids,ex,C.byref(count))==0
        assert all((25+ex[10*a]if ex[10*a]else 0)==z[3*(a+1)] for a in range(25))
        ts,nsl,tbuf=measure(cost,'encode_legacy_template',template,model,story,canonical)
        spec=(C.c_uint8*225)()
        st2=(U64*4)()
        assert measure(cost,'specialize_legacy',lib.legacy,f,model.field,tbuf,len(ts),spec,st2)==0
        aliases=sum(d in (481,482) and op not in (16,17)for op,d,x,g,k,t in ts)
        a,b=1+(j+7)%25,1+(j+2)%9
        q=question(a,b)
        assert model.encode(story,q)==(substitute(ts,a,b),nsl)
        assert model.infer(story,q)==TOKENS[spec[9*(a-1)+b-1]]
        err=0
        for a in range(25):
            for b in range(1,10):
                y=ex[10*a+b]
                err+=spec[9*a+b-1]!=(25+y if y else 0)
        stats.update(dict(stories=1,all_history=225,nonempty_legacy=225-bytes(spec).count(b'\0'),
            mismatches=err,mismatching_stories=err!=0,alias_stories=aliases!=0,alias_events=aliases,
            mismatches_without_alias=err if not aliases else 0,legacy_nonroom=st2[3],
            legacy_calls=st2[2],legacy_rows=225*len(ts),legacy_history_blocks=st2[0],
            sparse_calls=count.value,zero_ids=sum(c==0 for c in ids),single_room_ids=sum(0<c<=18 for c in ids),
            multi_room_ids=sum(c>18 for c in ids),neutral_rows=len(s),room_updates=st[1],
            dense_ids=sum(c>=1574869267 for c in ids)))
        if not (j+1)%5000:print('completed',j+1,file=sys.stderr,flush=True)
    outsha=digest(b''.join((json.dumps(x,ensure_ascii=False)+'\n').encode()for x in answers))
    return dict(counts=stats,rows=len(rows),input=INPUT,child=CHILD,output=outsha,
        output_matches_sealed=outsha==PRED,timing=cost,bridge_sha=sha,
        files={k:digest((HERE/k).read_bytes())for k in ('scene_stream.py','scene_bridge.c','scene_legacy.c','scene_legacy.py')})
if __name__=='__main__':
    print(json.dumps(run(*[Path(x).resolve()for x in sys.argv[1:]]),sort_keys=True,indent=1))
