"""Change the asset pool and group order separately, run JVM again, test packet limits."""
from pathlib import Path
import struct,io,tempfile,sys,random,json,hashlib,subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from grid_mobile_local import run

def audit(root,fixture):
    source=(fixture/'packet.bin').read_bytes()
    key=json.loads((fixture/'blind.json').read_bytes())
    assert key['packet']==hashlib.sha256(source).hexdigest()
    stream=io.BytesIO(source)
    header=stream.read(8+4*4*97+4)
    pool=[]
    for k in range(int.from_bytes(header[-4:],'big')):
        b=stream.read(5);pool.append(b+stream.read(int.from_bytes(b[1:],'big')))
    count=stream.read(4)
    groups=[struct.unpack('>4I',stream.read(16))for _ in range(int.from_bytes(count,'big'))]
    assert not stream.read(1)
    gen=random.Random(556211)
    u=list(range(len(pool)));g=list(range(len(groups)))
    gen.shuffle(u);gen.shuffle(g)
    assert u!=sorted(u) and g!=sorted(g)
    translated={v:i for i,v in enumerate(u)}
    body=header+b''.join(pool[i]for i in u)+count
    refs=b''.join(struct.pack('>4I',*(translated[k]for k in groups[j]))for j in g)
    pkt=body+refs
    key['rows']=[key['rows'][i]for i in g]
    key['packet']=hashlib.sha256(pkt).hexdigest()
    bad=[]
    with tempfile.TemporaryDirectory()as tmp:
        td=Path(tmp);(td/'packet.bin').write_bytes(pkt)
        (td/'blind.json').write_text(json.dumps(key))
        result=run(root,td)
        def local(*args):
            r=subprocess.run(['java','-Duser.home='+tmp,'-Djava.awt.headless=true','-Djava.io.tmpdir='+tmp,*args],
                capture_output=True,text=True,cwd=tmp,timeout=60)
            return r
        assert local(str(HERE/'BuildLocal.java'),'-d',tmp,str(HERE/'Grid.java'),str(HERE/'GridDesktop.java')).returncode==0
        for case,x in [('magic',b'w'+pkt[1:]),('nan',pkt[:8]+struct.pack('>f',float('nan'))+pkt[12:]),
            ('invalid_pool_length',header[:-4]+struct.pack('>I',257)+pkt[len(header):]),
            ('truncated',pkt[:len(header)+9]),('modality',header+b'\4'+pkt[len(header)+1:]),
            ('bad_reference',body+struct.pack('>I',len(u))+refs[4:]),('trailer',pkt+b'X')]:
            (td/'bad').write_bytes(x)
            r=local('-cp',tmp,'org.hepta.chromaread.GridDesktop','bad','out')
            assert r.returncode!=0 and not r.stdout and ('IllegalArgumentException' in r.stderr or 'EOFException'in r.stderr)
            bad.append(case)
    return dict(backend=result['backend'],reordered_packet=key['packet'],seed=556211,
        moved_assets=sum(a!=b for a,b in enumerate(u)),moved_groups=sum(a!=b for a,b in enumerate(g)),
        all_reference_equal=result['scores']['all_reference_equal'],outcomes=result['scores']['summary'],invalid_refused=bad)
if __name__=='__main__':
    if not __debug__:raise ValueError('asserts disabled')
    print(json.dumps(audit(*(Path(s).resolve()for s in sys.argv[1:])),indent=1,sort_keys=True))
