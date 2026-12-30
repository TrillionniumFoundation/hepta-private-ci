"""Private assembly of the original neuron_vocab role with a bank-aware dispatch function."""
from registry import *
from struct import pack as binary,iter_unpack

def splice():
    first=(NV/'vocab.rs').read_text()
    src=(first[:first.index('#[derive(Clone)]\nstruct Bank')] +
         (HERE/'policy.rs').read_text().split('// runner')[0] +
         first[first.index('    fn code(&self,'):first.index('// Input has neither')] +
         (HERE/'policy.rs').read_text().split('// runner')[1])
    need(src.count('if i == 30 {')==1)
    src=src.replace('if i == 30 {','if i == 60 {')
    start=src.index('let mut changed = rt.model_request(')
    end=src.index('rejects += 1;',start)+len('rejects += 1;')
    original=src[start:end]
    bad=original.replace('changed.generation = Generation::new(age + 1).unwrap();',
                         'changed.weights_digest = tag("different.registry.same.generation");')
    need(bad!=original)
    return src[:end]+'\n            '+bad+src[end:]

def emit(tmp,t,u,groups):
    compiler.HERE=HERE
    b=compiler.load(tmp)
    tree=tmp/'compiled'
    for name,n,key in b.entries():
        raw=(tree/name).read_bytes()
        need(len(raw)==n and b.sha1(b'blob %d\0'%n+raw).hexdigest()==key)
    manifest=b.CARGO.replace('[dependencies]\n','[dependencies]\ncodex-hepta-infer-core = { path = "hepta-infer-core" }\n')
    (tree/'Cargo.toml').write_text(manifest)
    before='name = "neuron-consumer"\nversion = "0.0.1"\ndependencies = [\n'
    lock=(BASE/'Cargo.lock').read_text()
    need(lock.count(before)==1)
    (tree/'Cargo.lock').write_text(lock.replace(before,before+' "codex-hepta-infer-core",\n'))
    src=tree/'src'
    blobs=[compiler.shard(m,k) for m in (t,u) for k in range(30)]+[compiler.limb()]
    coo=sig([sha(C.snapshot(m)) for m in (t,u)])
    seal='const SEALED:[&str;61]='+json.dumps(list(map(sha,blobs)))+';\n'
    seal+='const RELATIONS:[u16;41]='+json.dumps(REL)+';\n'
    seal+=f'const SOURCE:&str="{coo}";\n'
    seal+='const ART:[&[u8];61]=['
    for i,v in enumerate(blobs):
        (src/str(i)).write_bytes(v)
        seal+=f'include_bytes!("{i}"),'
    registries=[b''.join(binary('<4I',*a,*([0]*(4-len(a)))) for a in rows) for rows in groups]
    seal+='];\nconst REGHASH:[&str;3]='+json.dumps(list(map(sha,registries)))+';\n'
    seal+='const REGISTRY:[&[u8];3]=['
    for i,v in enumerate(registries):
        (src/f'set{i}').write_bytes(v)
        seal+=f'include_bytes!("set{i}"),'
    (src/'seal.rs').write_text(seal+'];\n')
    (src/'main.rs').write_text(splice())
    (src/'role.rs').write_bytes((NV/'role.rs').read_bytes())
    b.cargo(tree,'build','--locked','--quiet')
    return tree/'target/debug/neuron-consumer',dict(parameters=sum(map(len,blobs)),
        widths=[int.from_bytes(v[12:14],'little') for v in blobs[:-1]],
        pair=coo,source=sha((src/'main.rs').read_bytes()),registries=list(map(len,registries)))

def run(tmp,exe,ordered,physical):
    need(len(physical)%24==0)
    payload=binary('<4sII',b'NWP1',len(ordered),len(physical)//24)
    payload+=b''.join(binary('<6H',*q) for q in ordered+physical)
    with tempfile.TemporaryDirectory(dir=tmp,prefix='journals-') as sandbox:
        out=subprocess.check_output([exe],cwd=sandbox,input=payload)
        need(not list(Path(sandbox).iterdir()))
    width=18*len(ordered)
    report=json.loads(out[9*width:])
    need(report['input']==sha(payload) and report['authority']=='DENY_ALL' and report['external_actions']==0)
    need(report['registry_denials']==4 and report['undo_denials']==3 and len(report['stages'])==9)
    preds=[]
    for i,v in enumerate(report['stages']):
        raw=out[i*width:i*width+width]
        need(sha(raw)==v['numeric'] and len(v['formal'])*24==len(physical))
        preds.append([list(x) for x in iter_unpack('<BH5HBI',raw)])
    return preds,report
