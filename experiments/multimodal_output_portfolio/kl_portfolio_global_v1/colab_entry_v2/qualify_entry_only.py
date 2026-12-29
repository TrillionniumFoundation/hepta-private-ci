"""Eight bounded argv/path/parser fixtures; never import or call scientific source."""
import argparse
import ast
import contextlib
import hashlib
import io
import json
import os
from pathlib import Path
import resource
import time


def normalize_entry_argv(argv, script_file):
    """Only the formal provider's single repeated absolute script path is removed."""
    args = list(argv)
    if len(args) == 1:
        try:
            supplied = Path(args[0])
            if supplied.is_absolute() and supplied.resolve() == Path(script_file).resolve():
                return []
        except (OSError, RuntimeError, ValueError):
            pass
    return args


def parser():
    p=argparse.ArgumentParser(prog="code.py")
    p.add_argument("--output",type=Path,default=Path("first_qualification_v1"))
    p.add_argument("--artifact",type=Path,default=Path("KL_PORTFOLIO_ACTUAL_V1.zip"))
    p.add_argument("--expected-source-sha")
    p.add_argument("--child",action="store_true",help=argparse.SUPPRESS)
    return p


def write(path,value):
    data=(json.dumps(value,sort_keys=True,indent=2)+"\n").encode()
    with path.open("xb")as stream:stream.write(data);stream.flush();os.fsync(stream.fileno())
    assert path.read_bytes()==data
    return {"path":path.name,"bytes":len(data),"sha256":hashlib.sha256(data).hexdigest()}


def main():
    resource.setrlimit(resource.RLIMIT_CPU,(10,15))
    resource.setrlimit(resource.RLIMIT_AS,(268435456,268435456))
    root=Path(__file__).resolve().parent;source=root/"source/kl_portfolio_once.py"
    body=source.read_bytes();tree=ast.parse(body);compile(tree,str(source),"exec")
    own=ast.parse(Path(__file__).read_bytes())
    canonical=lambda t:ast.dump(next(n for n in t.body if isinstance(n,ast.FunctionDef)and n.name=="normalize_entry_argv"),include_attributes=False)
    assert canonical(tree)==canonical(own)
    old=root.parent/"runtime_hia_ndu_kl_portfolio_solver_v1/source/kl_portfolio_once.py"
    original=old.read_bytes();old_tree=ast.parse(original)
    assert hashlib.sha256(original).hexdigest()=="a7054c4b44b0862b4ee2a82213425acf274e13b9b61f8684c620ebdde3ed78b7"
    text=body.decode();begin=text.index("def normalize_entry_argv(");end=text.index("def main():",begin)
    reversed_text=(text[:begin]+text[end:]).replace("parser.parse_args(normalize_entry_argv(sys.argv[1:], __file__))","parser.parse_args()")
    assert reversed_text.encode()==original
    before=[n for n in old_tree.body if not(isinstance(n,ast.FunctionDef)and n.name=="main")]
    after=[n for n in tree.body if not(isinstance(n,ast.FunctionDef)and n.name in("main","normalize_entry_argv"))]
    assert ast.dump(ast.Module(body=before,type_ignores=[]),include_attributes=False)==ast.dump(ast.Module(body=after,type_ignores=[]),include_attributes=False)
    out=root/"entry_actual_v1";out.mkdir(exist_ok=False);started=time.monotonic()
    pin={"bytes":len(body),"sha256":hashlib.sha256(body).hexdigest()}
    repeated=str(source);equivalent=str(source.parent/".."/source.parent.name/source.name)
    cases=[("E01_empty",[],[],0,False),
           ("E02_repeated_absolute",[repeated],[],0,False),
           ("E03_absolute_equivalent",[equivalent],[],0,False),
           ("E04_child_unchanged",["--child","--output","child","--expected-source-sha",pin["sha256"]],None,0,True),
           ("E05_other_absolute",[str(source.parent/"other.py")],None,2,None),
           ("E06_relative_self",["source/kl_portfolio_once.py"],None,2,None),
           ("E07_not_single",[repeated,"--child"],None,2,None),
           ("E08_unknown_flag",["--unrecognized"],None,2,None)]
    write(out/"REQUEST.json",{"source":pin,"cases":cases,"scope":"pure entry clone only","scientific_imports":0,"scientific_calls":0})
    results=[]
    for name,raw,expected,exit_expected,child_expected in cases:
        raw_before=list(raw)
        normalized=normalize_entry_argv(raw,source)
        stdout=io.StringIO();stderr=io.StringIO();returned=None;code=0
        with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
            try:
                ns=parser().parse_args(normalized)
                returned={k:str(v)if isinstance(v,Path)else v for k,v in vars(ns).items()}
            except SystemExit as error:code=error.code
        record={"case":name,"raw_argv":raw,"normalized_argv":normalized,"parser_exit":code,
                "full_return":returned,"stdout":stdout.getvalue(),"stderr":stderr.getvalue()}
        receipt=write(out/(name+".json"),record)
        assert normalized==(raw if expected is None else expected)and code==exit_expected
        if child_expected is not None:assert returned["child"]is child_expected
        assert raw==raw_before
        results.append({"case":name,"passed":True,"original":receipt})
    report={"passed":True,"cases":8,"parser_returns":4,"expected_parser_exits2":4,
            "normalizer_calls":8,"parser_calls":8,"source":pin,"source_before_after_equal":source.read_bytes()==body,
            "all_non_main_AST_identical_to_V1":True,"scientific_imports":0,"scientific_calls":0,
            "full_originals":results,"wall_seconds":time.monotonic()-started}
    write(out/"RESULT.json",report)
    print(json.dumps(report,sort_keys=True))


if __name__=="__main__":main()
