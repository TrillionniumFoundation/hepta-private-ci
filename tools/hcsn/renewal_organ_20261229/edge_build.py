"""Assemble the compact 0.1B event path for an offline CPU, no pip install."""
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
from tempfile import TemporaryDirectory
import argparse
import ast
import numpy as np
import cell_workbench as cell
import intent_patch

ROOT=Path(__file__).resolve().parent


def functions(name,names):
    source=(ROOT/name).read_text()
    found={n.name:ast.get_source_segment(source,n) for n in ast.parse(source).body
           if isinstance(n,ast.FunctionDef)}
    return "\n\n".join(found[k] for k in names)+"\n"


def main(root,out,fixed=False):
    cell.load(root)
    with TemporaryDirectory() as tmp:
        d=Path(tmp)
        for key in ("hia_q38.hepta","qt_intent.py","qt_intent_worker.py",
                    "second_reader.py","edge_demo.py","edge_sql.py"):
            (d/key).write_bytes((ROOT/key).read_bytes())
        # Python 3.9 has no strict keyword. Keep the length assertion explicitly.
        h=(ROOT/"hia_q38.py").read_text()
        expected="            env = dict(zip(params, arguments, strict=True))"
        if h.count(expected)!=1:
            raise ValueError("HIA source changed")
        h=h.replace(expected,'            if len(params)!=len(arguments):\n'
                             '                raise ValueError("block arity")\n'
                             '            env = dict(zip(params, arguments))')
        (d/"hia_q38.py").write_text(h)
        with np.load(root/"0.1B.npz",allow_pickle=False) as z:
            # The visual ink head is not touched by the lexical forward.
            np.savez_compressed(d/"0.1B.npz",**{k:z[k] for k in sorted(z.files) if k!="ink.weight"})
        (d/"stable_clock.npz").write_bytes((root/"stable_clock.npz").read_bytes())
        r=intent_patch.create(root,d/"intent.npz")
        if r["payload"]!="29d0d494994527b3e4bdcc7c5da615d73f7a43c79f2ccbc93f3313e567924e82":
            raise ValueError("not the frozen v2")
        numerical="""import numpy as np
import re

def expit(x):
    return 1/(1+np.exp(-x))

def exprel(x):
    return np.divide(np.expm1(x),x,out=np.ones_like(x),where=x!=0)

def logit(x):
    return np.log(x/(1-x))

"""
        (d/"terminal_cpu.py").write_text(numerical+functions(
            "terminal_cpu.py",("check","features","coef")))
        head="""import numpy as np
import hia_q38 as h
import terminal_cpu as tc
from terminal_cpu import expit,logit
Q,S=h.Q,h.S
ZERO=(0,)*20
GROUPS=((8,0,1),(9,2,3),(10,4,5),(11,6,7),(12,13))
COUNTS=np.array([32**len(g) for g in GROUPS])

"""
        (d/"cell_workbench.py").write_text(head+functions("cell_workbench.py",
            ("checked","body","encode","advance","decode","route")))
        if fixed:
            (d/'edge_precision.py').write_bytes((ROOT/'edge_precision.py').read_bytes())
            decode=functions("cell_workbench.py",("decode",))
            decode=decode.replace("y@p['V']","project(y,p['V'].T)")
            decode=decode.replace("y@p['decoder'][:14].T","project(y,p['decoder'][:14])")
            if "@" in decode:
                raise ValueError("unexpected BLAS operation")
            (d/'cell_workbench.py').write_text(head+
                "from edge_precision import body, encode, latent, project\n"+
                functions("cell_workbench.py",("checked","advance","route"))+"\n"+decode)
            demo=(d/'edge_demo.py').read_text()
            old='y=last+24**-.5*((3*(b-.375))@p["out"].T+p["bias"])'
            if demo.count(old)!=1:
                raise ValueError('missing output')
            (d/'edge_demo.py').write_text(demo.replace(old,'y=cell.latent(last,b,p)').replace(
                '    verify()','    import warnings\n    warnings.simplefilter("error",RuntimeWarning)\n    verify()'))
            sql=(d/'edge_sql.py').read_text().replace('require(sorted(priority.tolist())',
                'require(priority.dtype.kind in "iu" and priority.shape==(7,) and sorted(priority.tolist())')
            (d/'edge_sql.py').write_text(sql)
        files=sorted(d.iterdir())
        manifest=d/"SHA256SUMS"
        manifest.write_text("".join(sha256(p.read_bytes()).hexdigest()+"  "+p.name+"\n" for p in files))
        with ZipFile(out,"x") as bundle:
            for p in files+[manifest]:
                member=ZipInfo(p.name,(2026,12,29,0,0,0))
                member.compress_type=ZIP_DEFLATED
                bundle.writestr(member,p.read_bytes(),compresslevel=9)
    print(sha256(out.read_bytes()).hexdigest(),out.stat().st_size)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("root",type=Path)
    ap.add_argument("output",type=Path)
    ap.add_argument("--fixed",action="store_true")
    args=ap.parse_args()
    main(args.root,args.output,args.fixed)
