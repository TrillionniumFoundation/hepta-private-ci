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
    lab=once(read('Lab.java'),'lab.audit.toString().hashCode()};',
             'lab.audit.toString().hashCode(),lab.firstSaved==null?-1:Integer.parseInt(lab.firstSaved)};')
    write('Lab.java',lab)
    write('Draft.java',(HERE/'Draft.java').read_text())
    if not android:
        desktop=once(read('Desktop.java'),'Lab.suite(new Desktop(),seed,compact)','Draft.render(new Desktop())')
        write('Desktop.java',desktop)
        return
    for k in ('AndroidManifest.xml','Screen.java'):write(k,read(k))
    write('Ledger.java',(HERE/'Ledger.java').read_text())
    probe=once(read('EyeProbe.java'),'Lab.suite(new Screen(self),247709L,true)','Ledger.test(new Screen(self))')
    write('EyeProbe.java',once(probe,'hepta.lab.pixel.v1','hepta.lab.pixel-ledger.v1'))
    b=read('build.py')
    for x,y in [
        ("'Lab.java','Eye.java','Lens.java']","'Lab.java','Eye.java','Lens.java','Draft.java','Ledger.java']"),
        ("'Lab','Lab$Surface')","'Lab','Lab$Surface','Draft','Ledger')"),
        ("b'getPixels',b'onDraw')","b'getPixels',b'onDraw',b'endTransaction',b':memory:')"),
        ("len(allclasses)==7","len(allclasses)==9"),
        ('hepta.lab.pixel.desktop.v1','hepta.lab.pixel-ledger.desktop.v1')]:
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
            '-cp',tmp,'lab.hepta.eye.Desktop','0','guard'],cwd=d,timeout=100))

def android():
    out=HERE/'.build'
    out.mkdir()
    materialize(out,True)
    r=json.loads(subprocess.check_output([sys.executable,'-B','build.py'],cwd=out,timeout=210))
    r['staging_sources']={k:sha((HERE/k).read_bytes()) for k in ('prepare.py','Draft.java','Ledger.java')}
    return r

if __name__=='__main__':
    need(len(sys.argv)==2 and sys.argv[1] in ('desktop','android'))
    obj=android() if sys.argv[1]=='android' else desktop()
    print(json.dumps(obj,sort_keys=True,separators=(',',':')))
