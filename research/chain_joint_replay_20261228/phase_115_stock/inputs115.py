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
    refs=json.loads((HERE/'reference115.json').read_bytes())
    build=json.loads((HERE/'build115.json').read_bytes())
    source=(runs/'rog-s115stockbuild.py').read_bytes()
    require(digest(source)=='a3571afffb872e8d46d166c632d845b48f5f71c87a0a33d1141cd847f7372bb4','observed build script')
    require(source.count(b'--locked')==3 and source.count(b'--offline')==3 and
            b'--no-run' in source and b'+1.96.0' in source and b"assert not (exe/'hepta-infer-worker-b04-retained').exists()" in source,'isolated build')
    require(build['tree'].encode() in source and build['prior'].encode() in source and
            build['patch_sha256'].encode() in source and build['selector'].encode() in source,'source and selector')
    parent_roster='96a13d72605da436d8e2933db058046108a0e39fc3fc3559a5ae8d3617e0f1d5'
    require(b"roster.count(extra)==1" in source and b"roster.replace(extra,'')" in source and
            parent_roster.encode() in source,'only one extra selector')
    expected={k:v['sha256'] for k,v in build['binaries'].items()}
    expected['cli']=build['cli']['sha256']
    expected['scr']=refs['data_sources']['exchange106.py']
    name='native115stock'
    raw=(runs/'rog-s115stock.py').read_bytes()
    mod=ast.parse(raw)
    selected=ast.literal_eval(assigned(mod,'sel'))
    require(ast.literal_eval(assigned(mod,'rid'))==name and selected==build['selector'],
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
    for var,base,suffix in (('root','r','step115/build/joint'),('target','r','step115/build/artifacts'),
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
    conf=assigned(mod,'cfg')
    require(isinstance(conf,ast.Dict),'test environment')
    keys=[ast.literal_eval(k) for k in conf.keys]
    require('HEPTA_B04_RETAINED_SHA256' not in keys and 'HEPTA_B04_WORKER_SHA256' in keys and
            'HEPTA_B04_POPULATION_SHA256' in keys and 'HEPTA_B04_WEIGHT_ROOT' in keys,'ordinary host only')
    require(raw.count(b"env.pop('HEPTA_B04_RETAINED_SHA256',None)")==1 and
            raw.count(b'HEPTA_B04_RETAINED_SHA256')==1 and raw.count(b'hepta-infer-worker-b04-retained')==1 and
            b"assert not (exe/'hepta-infer-worker-b04-retained').exists()" in raw,
            'explicit removal of alternate worker setting')
    require(b"env.pop('HEPTA_B04_RETAINED_SHA256',None)" in raw.split(b"child=subprocess.Popen(")[0],
            'before test launch')
    roster=json.loads((HERE/'build_runner115.json').read_bytes())['records'][8].split()[1]
    require(b'assert pin(roster.encode())==' in raw and roster.encode() in raw,
            'selector roster matches observed build')
    return dict(child_clears_retained=True,runner_roster_sha256=roster,build_sha256=digest(source),runner_sha256=digest(raw),selector=selected,rid=name,
                pins=pins,env=sorted(keys),stack_bytes=8388608,public_inputs=dict(values),
                parent_roster_sha256=parent_roster,added_selectors=1,fixture_worker_configured=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runs',type=Path)
    print(json.dumps(inspect(parser.parse_args().runs),sort_keys=True,indent=2))
