"""Build a CPU-only, offline semantic replay with no external service adapters."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import ast
import argparse

ROOT=Path(__file__).resolve().parent


def parts(name,*names):
    src=(ROOT/name).read_text()
    nodes={x.name:x for x in ast.parse(src).body if isinstance(x,ast.FunctionDef)}
    return "\n\n".join(ast.get_source_segment(src,nodes[x]) for x in names)+"\n"


def package(cards,output):
    if sha256(cards.read_bytes()).hexdigest()!="2f5716b825b9dd70cb9aa8e2911472cb7be292f3a02524550f1999ce6030428b":
        raise ValueError("card_v2 source")
    with ZipFile(cards) as z:
        files={n:z.read(n) for n in ["0.1B.npz","stable_clock.npz","intent.npz","cell_workbench.py",
            "edge_precision.py","hia_q38.hepta","hia_q38.py","terminal_cpu.py"]}
    def put(k,v):
        files[k]=v.encode()
    for k in ("role_stream.py","home_field.py","hwu_reference.py"):
        files[k]=(ROOT/k).read_bytes()
    files["home.json"]=(ROOT/"results/home_edit/edit.json").read_bytes()
    put("role_clock.py","""import numpy as np
import hia_q38 as f
import role_integer as check_stub
import edge_precision as ep
import cell_workbench as cell
import role_integer as sql
import role_integer as integer
import role_integer as demo
check=check_stub.require
from pathlib import Path
ROOT=Path(__file__).resolve().parent
"""+parts("card_run.py","propagate").replace("demo.cell","cell"))
    put("role_integer.py","""from hashlib import sha256
import numpy as np
from numbers import Integral
import sqlite3
import tempfile
from pathlib import Path
Q,S=1<<24,1<<38
B=Q*S+S-Q//2+1
"""+parts("edge_sql.py","require","integers","inserts","recurrence","run_local")+
            "\ncheck=require\n"+parts("edge_integer.py","canonical_rows","b_store","b_restore")+
            '\nimport cell_workbench as cell\n'+parts("edge_demo.py","process","digest"))
    put("home_eval.py","""from hia_q38 import S
ROWS=tuple((j,j+16,S//2,S//2,0) for j in range(16))+((0,)*5,)*4
Z=(0,)*20
""")
    put("edit_home.py","""import home_field, home_eval, hwu_reference, re
from hia_q38 import Q
import numpy as np
"""+parts("home_edit.py","features","word_sum"))
    slot=(ROOT/"slot_channel.py").read_text()
    put("slot_channel.py","import re\n"+slot[slot.index("Q,S="):slot.index("def packet(")])
    memory=(ROOT/"dialogue_memory.py").read_text()
    if memory.count("ask=request(line)")!=1:
        raise ValueError("memory API changed")
    put("dialogue_memory.py",memory[:memory.index("def main(")].replace(
        "ask=request(line)","ask=bool(line)"))
    transition=(ROOT/"dialogue_transition.py").read_text()
    put("dialogue_transition.py",transition[:transition.index("def regression(")])
    # Split the frozen head into an observation function and a symbolic reader.
    head=(ROOT/"dialogue_head.py").read_text()
    body=head[head.index("RULES="):head.index("def process(")]
    veto=next(line for line in body.splitlines() if "if re.search" in line)
    body=body.replace("check=ts.check","from role_integer import require as check")
    body=body.replace("def edit(engine,line,before,wide):","def observe(line):")
    body=body.replace("    y,c=engine.step", "    return x[:30],int(bool("+
            veto.strip()[3:-1]+"))\n\n\ndef read(engine,flags,veto,before,wide):\n"
            "    x=tuple(h.Q*v for v in flags)+(0,0)\n    y,c=engine.step")
    body=body.replace("    return x[:30],","    return [int(v!=0) for v in x[:30]],")
    body=body.replace(veto,"    if veto:")
    put("role_head.py","import re,slot_channel\nimport hia_q38 as h\n"+body)
    files["SHA256SUMS"]="".join(sha256(files[k]).hexdigest()+"  "+k+"\n" for k in sorted(files)).encode()
    with ZipFile(output,"x") as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,(2026,12,30,0,0,0))
            info.compress_type=ZIP_DEFLATED
            z.writestr(info,data,compresslevel=9)
    print(sha256(output.read_bytes()).hexdigest(),output.stat().st_size)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("cards",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    package(a.cards,a.output)
