"""Assemble from freshly reconstructed arrays and reviewed text templates.
This creates an independently named artifact; no published pin is relaxed.
"""
from rebuild import *
from zipfile import ZipFile,ZipInfo,ZIP_DEFLATED
import shutil

TARGET='78665453829defb9a959235524dd8cccd77cbfe1d54ab11475225af31833af72'
def assemble(folder,clock):
    ck=json.loads((R/clock/'proof.json').read_text())
    numerical=R/'edge_arrays'
    base=numerical/'0.1B.npz'
    intent=numerical/'intent.npz'
    stable=R/clock/'stable_clock.npz'
    assert sha(base)=='abc025091267e34a8e326828ff6f251c46fdb6daebe8e1153b9f452383389d3f'
    assert sha(intent)=='cd693749ad82531cd827a53b906ef353faeb4360b851c6b3752a37e610691a8c'
    assert sha(stable)==ck['proof']['patch_sha256']
    out=R/folder
    out.mkdir()
    for p in (base,intent,stable,D/'edge_precision.py',D/'hia_q38.hepta'):
        shutil.copyfile(p,out/p.name)
    # Use only the role members of edge_build, without executing any UI/ADB path.
    edge=extract('edge_build.py',['functions'],ROOT=D,ast=ast)
    src=(D/'edge_build.py').read_text()
    strings={n.targets[0].id:n.value.value for n in ast.walk(ast.parse(src))
      if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and
      isinstance(n.value,ast.Constant) and isinstance(n.value.value,str)}
    term=strings['numerical']+edge.functions('terminal_cpu.py',('check','features','coef'))
    (out/'terminal_cpu.py').write_text(term)
    dec=edge.functions('cell_workbench.py',('decode',))
    dec=dec.replace("y@p['V']","project(y,p['V'].T)").replace(
        "y@p['decoder'][:14].T","project(y,p['decoder'][:14])")
    assert '@' not in dec
    (out/'cell_workbench.py').write_text(strings['head']+
              "from edge_precision import body, encode, latent, project\n"+
              edge.functions("cell_workbench.py",("checked","advance","route"))+"\n"+dec)
    h=(D/'hia_q38.py').read_text()
    expected='            env = dict(zip(params, arguments, strict=True))'
    assert h.count(expected)==1
    h=h.replace(expected,'            if len(params)!=len(arguments):\n'
                         '                raise ValueError("block arity")\n'
                         '            env = dict(zip(params, arguments))')
    (out/'hia_q38.py').write_text(h)
    files={p.name:p.read_bytes() for p in out.iterdir()}
    assert set(files)=={'0.1B.npz','stable_clock.npz','intent.npz','cell_workbench.py',
                        'edge_precision.py','hia_q38.hepta','hia_q38.py','terminal_cpu.py'}
    # Only the source-to-source templates operating on fresh files. No legacy zip is loaded.
    role=(D/'role_build.py').read_text()
    start=role.index('    def put(k,v):')
    stop=role.index('    with ZipFile(output')
    template='def generate(files):\n'+role[start:stop]
    helper=extract('role_build.py',['parts'],ROOT=D,ast=ast)
    scope=dict(ROOT=D,parts=helper.parts,sha256=hashlib.sha256)
    exec(compile(template,'<fresh role templates>','exec'),scope)
    scope['generate'](files)
    for name,buf in files.items():
        assert Path(name).name==name
        if name.endswith('.py'):
            tree=ast.parse(buf)
            for node in ast.walk(tree):
                if isinstance(node,ast.Import):
                    assert not any(m.name in {'socket','http','requests','subprocess','urllib','PyQt5'} for m in node.names)
                if isinstance(node,ast.ImportFrom):
                    assert node.module not in {'socket','http','requests','subprocess','urllib','PyQt5'}
        if (out/name).exists():
            assert (out/name).read_bytes()==buf
        else:
            (out/name).write_bytes(buf)
    zipped=out.with_suffix('.zip')
    with ZipFile(zipped,'x') as z:
        for name,data in sorted(files.items()):
            info=ZipInfo(name,(2026,12,30,0,0,0))
            info.compress_type=ZIP_DEFLATED
            z.writestr(info,data,compresslevel=9)
    observed=sha(zipped)
    with ZipFile(zipped) as z:
        assert sorted(z.namelist())==sorted(files) and z.testzip() is None
        assert all(z.read(name)==buf for name,buf in files.items())
    report=dict(reference_role_sha256=TARGET,actual_role_sha256=observed,
                matched=observed==TARGET,bytes=zipped.stat().st_size,clock=ck,
                numpy=np.__version__,sha256={k:sha(out/k) for k in sorted(files)})
    (R/(folder+'.json')).write_text(json.dumps(report,indent=1,sort_keys=True)+'\n')
    print('archive',zipped,observed,zipped.stat().st_size,observed==TARGET,flush=True)
    return out

def check_package(out):
    # Only run newly assembled source, never a historical or extracted archive.
    sys.path.insert(0,str(out))
    import role_stream as role
    assert Path(role.__file__).resolve().parent==out
    sample=role.analyze(['play jazz','what is the weather tomorrow'])
    assert not sample['admission'] and sample['service_actions']==0
    assert len(sample['turns'])==2 and all(not r['execution'] for r in sample['turns'])
    print('smoke',sample,flush=True)
    (R/(out.name+'_smoke.json')).write_text(json.dumps(sample,indent=1,sort_keys=True)+'\n')

if __name__=='__main__':
    check_package(assemble('role_rebuilt','clock0'))
