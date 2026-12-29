"""Check prior pinned projections and the inert launcher texts only."""
from pathlib import Path
import argparse
import ast
import hashlib
import json

SOURCES={
 '108-joint/projection108.json':'2bf5bea54e3a2ac6d1aba34c8f7e42619e165dc7a38f47e8fb5da1dd778fa8a7',
 '115-stock/build115.json':'d9c1c4de544f7578a8c2e02eda1462dc9f4e0cee70c1a2600aa6c2850768da47',
 '115-stock/verified115.json':'76e54c939e2c7d31d8c66eea56d6fcb141f70e6c2a6c9f8398cf7a52b667540e',
 '115-stock/inputs115.json':'9758939eb05e09c32ea27db51db4de5a327f2117ec3ee0d9c7630a6c5c840f55',
 '115-stock/reference115.json':'55d76c344aa59f4290353f893d1ff95250e6441a586a9268dfae81875056dea5',
 'runs/rog-s123copy.py':'86ac14c52ca18e4266e2dc17d6289072feff8aca19873ac0217a34de3a2c7669',
 'runs/rog-s123fresh.py':'091105465d1c47621a5985858c4f86ad2490fa1924ddebb695d743a56fbef0bb',
 'runs/rog-s123revoke.py':'61b8324897270dfcbe314b842c5c4366a95b819da070f77b990faf74f04a958a'
}
RETAINED='hepta-infer-worker-b04-retained'


def need(condition,msg):
    if not condition:
        raise ValueError(msg)


def read(root,key):
    b=(root/key).read_bytes()
    need(hashlib.sha256(b).hexdigest()==SOURCES[key],'source hash mismatch')
    return b.decode() if key.endswith('.py') else json.loads(b)


def assignment(mod,name):
    [node]=[s.value for s in mod.body if isinstance(s,ast.Assign) and len(s.targets)==1 and
            isinstance(s.targets[0],ast.Name) and s.targets[0].id==name]
    return node


def inspect(root):
    old=read(root,'108-joint/projection108.json')
    base=read(root,'115-stock/build115.json')
    checked=read(root,'115-stock/verified115.json')
    earlier=read(root,'115-stock/inputs115.json')
    calibration=read(root,'115-stock/reference115.json')
    need(checked['tree']==base['tree'] and checked['retained_worker_installed'] is False and
         checked['test_sha256']==base['binaries'][base['test']]['sha256'],'115 stock identity')
    old_trial=old['build']['binaries'][RETAINED]
    need(old_trial==calibration['parent_binaries'][RETAINED],'retained identity')
    expected=dict(earlier['pins'])
    expected[RETAINED]=old_trial['sha256']
    records={}
    bodies=[]
    for key in ('copy','fresh','revoke'):
        raw=read(root,'runs/rog-s123'+key+'.py')
        mod=ast.parse(raw)
        for name,origin,value in [('root','r','step115/build/joint'),('target','r','step123/regression'),
                       ('exe','target','debug'),('binary','exe',base['test']),('X','r','step106/export'),
                       ('cli','X','build/debug/trnm-pon-node'),('scr','X','exchange106.py')]:
            expr=assignment(mod,name)
            need(isinstance(expr,ast.BinOp) and isinstance(expr.op,ast.Div) and expr.left.id==origin and
                 ast.literal_eval(expr.right)==value,'isolated paths')
        node=assignment(mod,'pins')
        pins={}
        for k,v in zip(node.keys,node.values,strict=True):
            if isinstance(k,ast.Name):
                prog=base['test'] if k.id=='binary' else k.id
            else:
                need(isinstance(k.op,ast.Div) and k.left.id=='exe','relative program')
                prog=ast.literal_eval(k.right)
            need(prog not in pins,'one declaration')
            pins[prog]=ast.literal_eval(v)
        need(pins==expected, 'launch pins')
        if key=='copy':
            need("r/'step79dispatch/build/debug'/f.name" in raw and "r/'step115/build/artifacts'/f.relative_to(target)" in raw and
                 "f.open('xb')" in raw and 'shutil.copyfileobj(' in raw and 'not target.exists()' in raw,
                 'disposable copy')
            need('subprocess.Popen(' not in raw and 'm[' not in raw and "'--ignored'" not in raw,'copy is not a test')
            continue
        selector=ast.literal_eval(assignment(mod,'sel'))
        name=ast.literal_eval(assignment(mod,'rid'))
        prev=old['cases']['native108'+key]
        need(name=='native123'+key and selector==prev['selector'],'same legacy selectors')
        [supplied]=[n for n in mod.body if isinstance(n,ast.For) and isinstance(n.iter,ast.List)]
        need(dict(ast.literal_eval(supplied.iter))==base['pinned_test_inputs'],'same fixed data')
        need(checked['roster_sha256'] in raw and base['tree'] in raw and base['receiver'] in raw and
             calibration['data_sources']['verify106.py'] in raw and raw.count('seal()')==3,'bound inputs')
        need("env['HEPTA_B04_RETAINED_SHA256']=pins[exe/'hepta-infer-worker-b04-retained']" in raw and
             "'HEPTA_B04_WORKER_SHA256':pins[exe/'hepta-infer-worker']" in raw and
             "'RUST_MIN_STACK':'8388608'" in raw and "'--ignored','--exact',sel,'--test-threads=1','--nocapture'" in raw and
             "'verify106.py','--linked','runs/'+rid" in raw,'test-compatible worker')
        bodies.append(raw.replace("sel='"+selector+"'",'sel').replace("rid='"+name+"'",'rid'))
        records[name]=dict(selector=selector,phases=prev['phases'],previous_caller=prev['caller'],
                           previous_report=prev['receiver']['report_sha256'])
    need(bodies[0]==bodies[1],'only run ID and selector may differ')
    return dict(sources=SOURCES,profiles=records,copy_starts_tests=False,only_schedule_fields_differ=True,
                controlled_stack=8388608,binaries=base['binaries'],retained=old_trial,tree=base['tree'],
                previous_tree=old['build']['tree'],commit=checked['published_commit'],stock_program=base['test'],
                roster_sha256=checked['roster_sha256'],pins=expected,public_inputs=base['pinned_test_inputs'],
                resolved=base['resolved'],expected_after=calibration['after'],commands=calibration['commands'],
                calibration=calibration['calibration'])


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    print(json.dumps(inspect(parser.parse_args().root),sort_keys=True,indent=2))
