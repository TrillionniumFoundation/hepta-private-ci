"""Reproduce the original HIA object, verify its bits, link C abort() separately with the Android NDK.
No binary patching. Same object and HIA program for both native platforms.
"""
from pathlib import Path
from hashlib import sha256
import os,sys,subprocess,tempfile,json,itertools,struct
ROOT=Path(__file__).resolve().parent
def sha(b):return sha256(b).hexdigest()
def write(n,b):
    t=ROOT/n
    if not t.exists():
        with t.open('xb')as f:f.write(b)
    assert t.read_bytes()==b
def build(dep,core):
    os.environ['TMPDIR']=tempfile.tempdir=str(ROOT)
    sys.path.insert(0,str(ROOT/'span'));sys.path.insert(0,str(dep.resolve()))
    from hepta import hia_program_native as native
    from hepta import hia_agent_assembly as asm
    from span_runtime import Span,attach,init,stream_weights,encode,integer,RESET,parse,direct,np
    from span_build import build as original
    official=json.loads((ROOT/'span/span_build.json').read_bytes())
    path=ROOT/'span/span.hepta'
    assert sha(path.read_bytes())==official['program']=='193f6b5dc0a4b6cb770d00e04e20e5cf877c952452c1895e3ef9c03a64706446'
    program=asm.assemble_program(path.read_text('ascii'))
    obj=native.emit_program_machine(program,foreign_buffer_exports=(('span',1<<20),))
    assert obj.implementation_sha256==official['compiler']=='9b6605202e8cc906128ad3f68b8ed43ca815486de5002d9afdde536565070991'
    assert obj.sha256==official['object']=='19641eedfa82d97eb12ac6f9fe86a9868cbffb122b94867181b1b6887377254a'
    model,_=attach(core.resolve())
    hold,_,_,ops=init(model);h,bank=stream_weights(hold,ops)
    mat=encode(h,bank)
    assert sha(mat)=='2addc6ce66101b26835d7dfc28e63ad433ba64c860302809c925fc88abddaa50'
    write('span.bin',mat)
    with tempfile.TemporaryDirectory(dir=ROOT) as td:
        t=Path(td);baseline=t/'baseline.so'
        native_report=original(dep.resolve(),baseline)
        assert native_report==official and sha(baseline.read_bytes())=='70cd830bf519bded8b6e027ab13ca730780a4fcb9c9b396e0e583d54dcd7f5b9'
        raw=obj.object_bytes
        assert raw[:4]==b'\x7fELF' and int.from_bytes(raw[16:18],'little')==1
        native.compile_program_machine(obj,program=program,output=t/'span.o',kind='object')
        assert (t/'span.o').read_bytes()==raw
        def run(*args):
            return subprocess.check_output(args,cwd=t,text=True,env=dict(os.environ,LC_ALL='C'))
        app=ROOT/'android';app.mkdir(exist_ok=True)
        ndk=Path(os.environ.get('ANDROID_HOME','/opt/android-sdk'))/'ndk/28.2.13676358/toolchains/llvm/prebuilt/linux-x86_64/bin'
        clang=ndk/'x86_64-linux-android26-clang'
        def link(name,*objects):
            run(clang,'-shared','-nostdlib','-fPIC','-fno-stack-protector','-O2','-Wall','-Werror',
                '-Wl,-z,now','-Wl,-z,relro','-Wl,-z,noexecstack','-Wl,-z,max-page-size=16384',
                '-Wl,--no-undefined','-Wl,-soname,'+name,'-Wl,--hash-style=both','-o',name,*objects,'-lc')
            return (t/name).read_bytes()
        so=link('libspan.so','span.o')
        assert so==link('libspan.so','span.o')
        jni=link('libspanjni.so',ROOT/'span_jni.c','-L.','-l:libspan.so')
        assert jni==link('libspanjni.so',ROOT/'span_jni.c','-L.','-l:libspan.so')
        imports=run('nm','-D','--undefined-only','libspan.so').strip().split()
        assert imports in (['U','abort@LIBC'],['U','abort'])
        assert '[libc.so]' in run('readelf','-d','libspan.so') and 'GLIBC' not in run('readelf','-V','libspan.so')
        write('libspan.so',baseline.read_bytes())
        write('android/libspan.so',so);write('android/libspanjni.so',jni)
        old=Span(baseline,h,bank)
        steps=[(dt,op,n)for op,n,dt in itertools.product(range(4),range(2),list(range(34))+[2**64-1])]
        # Compare all 24 bytes of each transition, including the initial clear.
        rows=[RESET]+steps
        expected=np.asarray(list(integer(rows,h,bank)),dtype='<u8')
        assert list(direct(rows))==expected[:,2].tolist()
        matrix=np.asarray(rows,dtype='<u8')
        for engine in (old,):
            engine.state=(1<<37,1<<37)
            assert engine.apply(matrix).tobytes()==expected.tobytes()
        return dict(official=native_report,object_bytes=sha(raw),app_sha256=sha(so),app_bytes=len(so),repeat=True,weights=sha(mat),
          probes=len(rows),exact_triples=sha(expected.tobytes()),android_imports=imports,android_glibc_tie=False,android_jni=sha(jni),ndk=run(clang,'--version').splitlines()[0],original_import='abort@GLIBC_2.2.5',
          compiler=run('ld','--version').splitlines()[0])
if __name__=='__main__':print(json.dumps(build(*(Path(n)for n in sys.argv[1:])),sort_keys=True))
