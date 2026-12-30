"""Deterministic staging for the locked pixel client with an isolated receipt observer."""
from pathlib import Path
import hashlib,json,shutil,sys,subprocess,tempfile
HERE=Path(__file__).resolve().parent
PARENT=HERE.parent/'pixel_cell'

def need(v):
    if not v:raise ValueError('unrecognized source or result')

def sha(x):return hashlib.sha256(x).hexdigest()

def once(text,a,b):
    need(text.count(a)==1)
    return text.replace(a,b,1)

def materialize(out,android):
    locked=(PARENT/'LOCK.json').read_bytes()
    need(sha(locked)=='b4c9558d359043055796e35ff4e247c8ae9efdf17dab3c65542e3e9c018da726')
    locks=json.loads(locked)['files']
    def read(k):
        data=(PARENT/k).read_bytes()
        need(locks[k]==sha(data))
        return data.decode()
    def write(k,s):
        with (out/k).open('xb') as f:f.write(s.encode())
    for k in ['Eye.java','Lens.java']:write(k,read(k))
    here=HERE.parent/'pixel_robust'
    raw=(here/'LOCK.json').read_bytes()
    need(sha(raw)=='c9008760daa8364c2afe86d09b3ee461f6fcd0bc7b2c6a3cca1eaae972dc2934')
    upstream=json.loads(raw)
    for name in ['pixel_robust/run.py','pixel_robust/PixelFault.java','pixel_robust/Robust.java','pixel_sparse/Sparse.java','pixel_cell/Desktop.java','pixel_cell/Lab.java']:
        need(sha((HERE.parent/name).read_bytes())==upstream[name])
    import importlib.util
    spec=importlib.util.spec_from_file_location('lab_runner',here/'run.py')
    runner=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(runner)
    with tempfile.TemporaryDirectory() as td:
        root=Path(td)
        runner.instrument(root)
        write('Lab.java',(root/'Lab.java').read_text())
    for k in ['Robust.java','PixelFault.java']:write(k,(here/k).read_text())
    write('Pair.java',(HERE/'Pair.java').read_text())
    write('Sparse.java',(PARENT.parent/'pixel_sparse/Sparse.java').read_text())
    if not android:
        desktop=once(read('Desktop.java'),'Lab.suite(new Desktop(),seed,compact)','Pair.test(new Desktop())')
        write('Desktop.java',desktop)
        return
    for k in ('AndroidManifest.xml','Screen.java'):write(k,read(k))
    probe=once(read('EyeProbe.java'),'Lab.suite(new Screen(self),247709L,true)','Pair.test(new Screen(self))')
    write('EyeProbe.java',once(probe,'hepta.lab.pixel.v1','hepta.lab.pixel-pair.v1'))
    b=read('build.py')
    for x,y in [
        ("'Lab.java','Eye.java','Lens.java']","'Lab.java','Eye.java','Lens.java','Sparse.java','Robust.java','Pair.java','PixelFault.java']"),
        ("'Lab','Lab$Surface')","'Lab','Lab$Surface','Robust','Robust$Ticket','Robust$1','PixelFault','Pair','Sparse','Sparse$Ticket','Sparse$1')"),
        ("len(allclasses)==7","len(allclasses)==15"),
        ('hepta.lab.pixel.desktop.v1','hepta.lab.pixel-pair.desktop.v1')]:
        b=once(b,x,y)
    write('build.py',b)

def desktop():
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        materialize(d,False)
        cc=['javac'] if shutil.which('javac') else ['java','-m','jdk.compiler/com.sun.tools.javac.Main']
        subprocess.run(cc+['-source','8','-target','8','-Xlint:-options','-encoding','US-ASCII',
            '-g:none','-d',tmp]+sorted(x.name for x in d.glob('*.java')),cwd=d,check=True)
        return json.loads(subprocess.check_output(['java','-Xmx192m','-Djava.awt.headless=true',
            '-cp',tmp,'lab.hepta.eye.Desktop','0','guard'],cwd=d,timeout=170))

def android():
    out=HERE/'.build'
    out.mkdir()
    materialize(out,True)
    r=json.loads(subprocess.check_output([sys.executable,'-B','build.py'],cwd=out,timeout=210))
    r['staging_sources']={k:sha((HERE/k).read_bytes()) for k in ('prepare.py','Pair.java')}
    return r

if __name__=='__main__':
    need(len(sys.argv)==2 and sys.argv[1] in ('desktop','android'))
    obj=android() if sys.argv[1]=='android' else desktop()
    print(json.dumps(obj,sort_keys=True,separators=(',',':')))
