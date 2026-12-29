"""Read the original orchestrator sources as inert text. Never import or execute them."""
import argparse
import ast
import hashlib
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent


def require(value, reason):
    if not value:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def assigned(code, name):
    nodes = [n.value for n in code.body if isinstance(n,ast.Assign) and len(n.targets)==1 and
             isinstance(n.targets[0],ast.Name) and n.targets[0].id==name]
    require(len(nodes)==1,'unique declaration')
    return nodes[0]


def inspect(runs):
    refs=json.loads((HERE/'references99.json').read_bytes())
    build=json.loads((HERE/'build_material99.json').read_bytes())
    records={}
    bodies=[]
    source=(runs/'rog-s99build.py').read_bytes()
    require(source.count(b'--locked')==3 and source.count(b'--offline')==3 and
            b'--no-run' in source and b'+1.96.0' in source,'build arguments')
    expected={k:v['sha256'] for k,v in build['binaries'].items()}
    expected['cli']=build['cli']['sha256']
    expected['scr']=refs['data_sources']['exchange97.py']
    for key,kind in [('revoke','revoked'),('fresh','fifth')]:
        name='native99'+key
        raw=(runs/f'rog-s99{key}.py').read_bytes()
        mod=ast.parse(raw)
        selected=ast.literal_eval(assigned(mod,'sel'))
        require(ast.literal_eval(assigned(mod,'rid'))==name and selected==refs['earlier'][kind]['selector'],
                'test selection')
        declared=assigned(mod,'pins')
        require(isinstance(declared,ast.Dict),'binary pins')
        pins={}
        for k,v in zip(declared.keys,declared.values,strict=True):
            if isinstance(k,ast.Name):
                label=build['test'] if k.id=='binary' else k.id
            else:
                require(isinstance(k,ast.BinOp) and isinstance(k.op,ast.Div) and isinstance(k.left,ast.Name)
                        and k.left.id=='exe','relative binary')
                label=ast.literal_eval(k.right)
            require(label not in pins,'one pin per executable')
            pins[label]=ast.literal_eval(v)
        require(pins==expected,'launcher versus actual binary bytes')
        require(b"target=r/'step99/build/artifacts'" in raw and b"X=r/'step97/exchange'" in raw,
                'new receiver and target')
        require(b"'--ignored','--exact',sel,'--test-threads=1','--nocapture'" in raw,'selector flags')
        require(b"'RUST_MIN_STACK':'8388608'" in raw and b"'HEPTA_TEST_SOCKET_TMPDIR':'/var/tmp'" in raw,
                'controlled stack and socket roots')
        normalized=raw.replace(("sel='"+selected+"'").encode(),b'sel').replace(("rid='"+name+"'").encode(),b'rid')
        bodies.append(normalized)
        records[name]=dict(sha256=digest(raw),selector=selected,bytes=len(raw))
    require(bodies[0]==bodies[1], 'launchers only differ in selector and run label')
    return dict(scripts=records, equal_except_case=True, common_sha256=digest(bodies[0]), stack_bytes=8388608,
                build_script_sha256=digest(source), pins=expected, explicit_test_selection=True)


def source_receipt(path):
    raw=path.read_bytes()
    known=json.loads((HERE/'source99.json').read_bytes())
    require(digest(raw)==known['source_receipt_sha256'], 'original publication receipt')
    actual=json.loads(raw)['hepta']
    fields=('after','ancestor','dest','files','parent','tree')
    subset={k:actual[k] for k in fields}
    subset['source_receipt_sha256']=digest(raw)
    require(subset==known, 'publication source subset')
    return subset


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--publication',action='store_true')
    args=parser.parse_args()
    data=source_receipt(args.source) if args.publication else inspect(args.source)
    print(json.dumps(data,sort_keys=True,indent=2))
