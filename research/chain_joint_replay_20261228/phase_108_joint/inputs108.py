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


def precheck(runs):
    refs=json.loads((HERE/'references108.json').read_bytes())
    basis=refs['binding']
    names={k:('rog-s108'+k+'.py') for k in ('build','patch','staged')}
    seen={k:(runs/v).read_bytes() for k,v in names.items()}
    original=seen['build']
    stage=seen['staged']
    expected={
        'build':'7f42d366e9a64ff6e4926efddc269a0f8bc74e2691d078f3a232725b88ca826c',
        'patch':'8b6d57c8324e16d22353d57336a8160f20477e01af71a6defd4db9187a3ba916',
        'staged':'cd0be13cdce1637f9808d4571b231c50f4e46c01c2edf2a95a227ebfd0c21e57'
    }
    require({n:digest(v) for n,v in seen.items()}==expected,'observed source')
    def paths(data,func):
        body=[n for n in ast.parse(data).body if isinstance(n,ast.FunctionDef) and n.name==func]
        require(len(body)==1,'function')
        declared=ast.literal_eval(assigned(body[0],'files'))
        line=[n.lineno for n in body[0].body if isinstance(n,ast.Assert) and "'diff', '--name-only'" in ast.unparse(n) and "set(files)" in ast.unparse(n)]
        require(len(line)==1,'diff assertion')
        return declared,line[0]
    wrong,site=paths(original,'copy')
    correct,at=paths(stage,'stage')
    boundary=b"target=d/'artifacts'"
    require(original.count(boundary)==stage.count(boundary)==1 and
            original.split(boundary)[1]==stage.split(boundary)[1],'unchanged build commands')
    require(site==31 and sorted(correct)==sorted(basis['updates']) and set(wrong).isdisjoint(correct),'path correction')
    require(b"'--reverse','--check'" in stage and basis['patch']['sha256'].encode() in original and
            basis['patch']['sha256'].encode() in stage and basis['after'].encode() in stage,'same patch')
    return dict(sources=expected,initial_paths=wrong,actual_paths=correct,assertion_site=site,
                staged_site=at,shared_build_body=digest(stage.split(boundary)[1]),target_created_after_check=True,
                patch_sha256=basis['patch']['sha256'])


def inspect(runs):
    refs=json.loads((HERE/'references108.json').read_bytes())
    build=json.loads((HERE/'build_material108.json').read_bytes())
    records={}
    bodies=[]
    source=(runs/'rog-s108staged.py').read_bytes()
    require(source.count(b'--locked')==3 and source.count(b'--offline')==3 and
            b'--no-run' in source and b'+1.96.0' in source,'build arguments')
    expected={k:v['sha256'] for k,v in build['binaries'].items()}
    expected['cli']=build['cli']['sha256']
    expected['scr']=refs['data_sources']['exchange106.py']
    for key,kind in [('revoke','revoked'),('fresh','fifth')]:
        name='native108'+key
        raw=(runs/f'rog-s108{key}.py').read_bytes()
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
        for var,base,suffix in (('root','r','step108/build/joint'),('target','r','step108/build/artifacts'),
                   ('X','r','step106/export'),('cli','X','build/debug/trnm-pon-node'),('scr','X','exchange106.py'),
                   ('exe','target','debug'),('binary','exe',build['test'])):
            expr=assigned(mod,var)
            require(isinstance(expr,ast.BinOp) and isinstance(expr.op,ast.Div) and isinstance(expr.left,ast.Name)
                    and expr.left.id==base and ast.literal_eval(expr.right)==suffix,'new receiver and target')
        [public]=[n for n in mod.body if isinstance(n,ast.For) and isinstance(n.iter,ast.List)]
        values=ast.literal_eval(public.iter)
        require(len(values)==5 and dict(values)==refs['pinned_test_inputs']==build['pinned_test_inputs'],
                'same public routing inputs')
        [seal]=[n for n in mod.body if isinstance(n,ast.FunctionDef) and n.name=='seal']
        args=[ast.get_source_segment(raw.decode(),node) for node in seal.body if isinstance(node,ast.Assert)]
        require(any('verify106.py' in v and refs['data_sources']['verify106.py'] in v for v in args) and
                any(build['tree'] in v for v in args) and any(build['receiver'] in v for v in args),
                'whole call source consistency')
        require(b"'verify106.py','--linked','runs/'+rid" in raw and raw.count(b'seal()')==3,'linked result')

        require(b"'--ignored','--exact',sel,'--test-threads=1','--nocapture'" in raw,'selector flags')
        require(b"'RUST_MIN_STACK':'8388608'" in raw and b"'HEPTA_TEST_SOCKET_TMPDIR':'/var/tmp'" in raw,
                'controlled stack and socket roots')
        normalized=raw.replace(("sel='"+selected+"'").encode(),b'sel').replace(("rid='"+name+"'").encode(),b'rid')
        bodies.append(normalized)
        records[name]=dict(sha256=digest(raw),selector=selected,bytes=len(raw))
    require(bodies[0]==bodies[1], 'launchers only differ in selector and run label')
    return dict(precheck=precheck(runs),scripts=records, equal_except_case=True, common_sha256=digest(bodies[0]), stack_bytes=8388608,
                build_script_sha256=digest(source), pins=expected,
                public_inputs=dict(values), linked_verifier=refs['data_sources']['verify106.py'], explicit_test_selection=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs',type=Path)
    parser.add_argument('--precheck',action='store_true')
    args=parser.parse_args()
    print(json.dumps((precheck if args.precheck else inspect)(args.runs),sort_keys=True,indent=2))
