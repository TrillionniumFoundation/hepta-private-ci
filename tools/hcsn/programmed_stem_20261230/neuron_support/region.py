"""Post-design regional artifact. Separate from locked operator and role execution."""
import itertools,struct,tempfile,subprocess,json,argparse,os
from pathlib import Path
import guard as G
import observe as O
import compile_guard as B
from calendar_form.contract import canonical,envelope,require
S=G.S
ROOT=G.ROOT
Q=4096


def formula():
    prior=G.E.weights()[0]
    cursor=0
    for _ in range(7):
        n=struct.unpack_from('<I',prior,cursor)[0]
        cursor+=n+4
    parts=[G.energy()[0]]
    totals=[[int(2*(i//32)+(i%8)//4==k) for i in range(64)]+[0] for k in range(4)]
    parts.append(G.E.linear('quadrants',totals)[0])
    w=[0]*(5*1024)
    for j in range(1024):
        w[j//256*1024+j]=Q
        w[4096+j]=-Q-16*(j%256)
    w.extend((1 if i%256==0 else 2)*int(i//256==k) for i in range(1024) for k in range(4))
    w.extend([511]*4)
    blob=struct.pack('<8s4H2I',b'HMCELL3\0',1,4,1024,4,Q,len(w))+struct.pack('<%dh'%len(w),*w)
    parts.append(blob)
    parts.append(G.E.linear('compare',[[1024,1,-1024,-1,0,0,0,0,0],[0,0,0,0,1024,1,-1024,-1,0]])[0])
    return prior[:cursor]+b''.join(struct.pack('<I',len(b))+b for b in parts)


def lock(write=False):
    doc=envelope(external_actions=0,formal_ticks=0,parent=G.lock(),weights=S.h(formula()),
        programs={f:S.h((ROOT/f).read_bytes()) for f in ('REGION_ZH.md','region.py','region.rs')})
    return G.E.prior.save('REGION_LOCK',doc,write,ROOT)


def binary(here):
    dep=here/'compiled/target/debug/deps'
    library,=dep.glob('libcodex_hepta_neuron-*.rlib')
    src=here/'region.rs'
    (here/'region.bin').write_bytes(formula())
    src.write_bytes((ROOT/'region.rs').read_bytes())
    target=here/'region'
    subprocess.run(['rustc','--edition','2024','-C','opt-level=1','--extern','codex_hepta_neuron='+str(library),
        '-L','dependency='+str(dep),str(src),'-o',str(target)],check=True,cwd=here,env=dict(os.environ,TMPDIR=str(here)))
    return target


def cases():
    return [bytes(p[2*(i//32)+(i%8)//4] for i in range(64)) for p in itertools.product((0,8,16),repeat=4)]


def run(here,home,public,write=False):
    digest=lock()
    seal=O.source.verify(public)
    exe=binary(here)
    bank=O.sets(home,public)
    bank['quadrants']=cases()
    records={}
    for name,rows in bank.items():
        raw=b''.join(rows)
        values=subprocess.check_output([exe],cwd=here,input=raw)
        require(len(values)==len(rows)*64)
        records[name]=dict(input=S.h(raw),output=S.h(values))
    doc=envelope(lock=digest,external_actions=0,formal_ticks=0,sources=seal,panels=records)
    G.E.prior.save('REGION',doc,write,ROOT)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--data',required=True,type=Path)
    p.add_argument('--public',required=True,type=Path)
    p.add_argument('--source',required=True,type=Path)
    a=p.parse_args()
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        here=Path(tmp)
        B.prepare(here,a.source)
        B.compile_native(here)
        run(here,a.data,a.public)
