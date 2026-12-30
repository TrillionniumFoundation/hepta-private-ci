"""Rebuild JNI bridge. ABI copies and checked lengths only, no recurrence."""
from pathlib import Path
import sys,os,subprocess,shutil,json,hashlib
ROOT=Path(__file__).resolve().parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def build():
    assert sha(ROOT/'libspan.so')=='70cd830bf519bded8b6e027ab13ca730780a4fcb9c9b396e0e583d54dcd7f5b9'
    assert sha(ROOT/'span.bin')=='2addc6ce66101b26835d7dfc28e63ad433ba64c860302809c925fc88abddaa50'
    assert sha(ROOT/'process_gates.bin')=='82ba67c68c56dc0272f6cd3618d8e059e7dbb6b41a2bad57d41ce4b2d9c85c7c'
    cc=shutil.which("cc")
    jdk=Path(shutil.which("javac")).resolve().parents[1]
    def run(*cmd):
        r=subprocess.run(cmd,cwd=ROOT,capture_output=True,text=True,env=dict(os.environ,TMPDIR=str(ROOT),LC_ALL='C'),timeout=60)
        if r.returncode:raise RuntimeError(r.stderr[-640:])
        return r.stdout
    if (ROOT/'libspanjni.so').exists() or (ROOT/'classes').exists():raise ValueError('occupied')
    run(cc,'-O2','-Werror','-Wall','-fPIC','-shared','-fno-stack-protector','-nostdlib','-nodefaultlibs',
        '-I',jdk/'include','-I',jdk/'include/linux','-Wl,-soname,libspanjni.so','-Wl,--no-undefined',
        '-Wl,-z,now','-Wl,-z,relro','-Wl,-z,noexecstack','-Wl,-z,max-page-size=16384','-Wl,--hash-style=both',
        '-Wl,-rpath,$ORIGIN','span_jni.c','-L.','-l:libspan.so','-o','libspanjni.so')
    report={}
    for f in ('libspan.so','libspanjni.so'):
        h=run('readelf','-d',f)
        assert 'TEXTREL' not in h
        lines=[x.split('[')[-1].split(']')[0]for x in h.splitlines()if '(NEEDED)'in x]
        assert lines==(['libc.so.6'] if f=='libspan.so'else ['libspan.so'])
        report[f]=dict(needed=lines,sha256=sha(ROOT/f),bytes=(ROOT/f).stat().st_size)
    run('javac','-encoding','UTF-8','-d','classes',
        'processhost/ProcessField.java','processhost/GateHost.java','SpanHost.java','SpanSwing.java')
    print(json.dumps(report,sort_keys=True))
if __name__=='__main__':build()
