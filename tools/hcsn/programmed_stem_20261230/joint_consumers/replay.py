"""Create local, isolated workers with fixed code and either source or recovered weights."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from archive import Archive, STEM, BASE, ORDER, PREFIX, SHAPE, check, logical, catalog, sha, expand

LEASE = 'tools/hcsn/leased_stem_20261230'
ARTIFACT = LEASE+'/hepta_hcsn_leased_stem_v1.npz'
DELIVERY = 'c313ecd5f2f1751babe120d149d6fb47da4c410600da5dc908f0ec67153e073e'
CODE = (
    'stem.py','hia_theta.py','action_field/field.py','action_field/parameters.py',
    'intent/weights.py','intent/route.py','intent_stream/online.py',
    'intent_fast/stream.c','intent_fast/fast.py','intent_control/transformer.py',
    'bilingual/lex.py','bilingual/cell.py',
    'bilingual_slots/__init__.py','bilingual_slots/weights.py','bilingual_slots/parser.py',
    'bilingual_slots/temporal.py','bilingual_slots/sandbox.py',
    'context_edit/context.py','table_cell/model.py','table_where/where.py',
    'composition/model.py','voice_output/__init__.py','voice_output/synthesis.py',
    'stem_capacity/bank.py','stem_capacity/params.json','stem_capacity/LOCK.json',
    'stem_capacity/ORIGIN.json','stem_capacity/PLAN_ZH.md',
    'modal_voice/__init__.py','modal_voice/source.py','modal_words/__init__.py','modal_words/tract.py',
    'modal_spelling/__init__.py','modal_spelling/alphabet.py','modal_spelling/receiver.py')
Q24 = ('research/hcsn_foundation_20261227/hia/q24_lerp.so.base64',
       'tools/hcsn/foundation_20261227/hia/q24_lerp.hepta',
       'tools/hcsn/foundation_20261227/hia/q24_lerp.core.json')


def put(folder,name,raw):
    p=folder/name
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('xb') as f:
        f.write(raw)


def verified_source(main,name,expected):
    raw=(main/name).read_bytes()
    check(sha(raw)==expected)
    return raw


def runtime(folder,main,hia):
    # Copy only the source closure. Do not stage an original NPZ or HEAD here.
    raw=verified_source(main,LEASE+'/MANIFEST.json',DELIVERY)
    index={e['path']:e['sha256'] for e in json.loads(raw)['files']}
    for suffix in ('__init__.py','model.py','owner.py','hia_kernel.py','affine_step.hepta'):
        name=LEASE+'/'+suffix
        put(folder,name,verified_source(main,name,index[suffix]))
    deps=verified_source(main,LEASE+'/SOURCE_DEPENDENCIES.json',index['SOURCE_DEPENDENCIES.json'])
    for spec in json.loads(deps):
        put(folder,spec['path'],verified_source(main,spec['path'],spec['sha256']))
    for name in CODE:
        put(folder,name,(STEM/name).read_bytes())
    for name in Q24:
        put(folder,name,(hia/name).read_bytes())
    put(folder,'consumer.py',(HERE/'consumer.py').read_bytes())


def expected():
    return {**{ARTIFACT if k=='lease' else k:v['raw'] for k,v in catalog()['archive'].items()},**BASE}


def stage(folder,main,hia,restored):
    runtime(folder,main,hia)
    pins=expected()
    for name in pins:
        if restored is None:
            data=((main if name==ARTIFACT else STEM)/name).read_bytes()
        elif name in BASE:
            data=restored.lexical[name]
        else:
            data=restored.parts['lease' if name==ARTIFACT else name]
        check(sha(data)==pins[name])
        put(folder,name,data)
    put(folder,'PINS.json',json.dumps(pins,sort_keys=True).encode())


def launch(folder,compiler,text=None):
    env=dict(PATH=os.environ['PATH'],OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
             OMP_NUM_THREADS='1',HEPTA_REPO_ROOT=str(folder),TMPDIR=str(folder))
    cmd=[sys.executable,'-IB','consumer.py',str(compiler.resolve())]
    payload=None
    if text is not None:
        check(type(text) is str and 1<=len(text)<=1024 and text.isprintable())
        cmd.append('local')
        payload=json.dumps(text).encode()
    result=subprocess.run(cmd,cwd=folder,env=env,input=payload,capture_output=True,check=False)
    if result.returncode!=0:
        raise RuntimeError(result.stderr.decode())
    return json.loads(result.stdout)


def query(image,main,compiler,hia,text):
    """One fresh local synthetic-calendar request. Only the recovered weights enter."""
    check(type(text) is str and 1<=len(text)<=1024 and text.isprintable())
    arch=Archive.load(image)
    (HERE/'.scratch').mkdir(exist_ok=True)
    with TemporaryDirectory(dir=HERE/'.scratch') as tmp:
        stage(Path(tmp),Path(main),Path(hia),arch)
        return launch(Path(tmp),Path(compiler),text)


def fail(f,*args):
    try:
        f(*args)
    except ValueError:
        return 1
    raise AssertionError('unexpected acceptance')


def damage(raw,small):
    m=catalog()
    table=m['archive']
    n=sum(p['compressed'] for p in table.values())
    values=np.frombuffer(raw,'u1').reshape(SHAPE)
    b=logical(values)
    payload=np.packbits(b[PREFIX:PREFIX+8*n],bitorder='little').tobytes()
    damaged=0
    sections=0
    for name,p in table.items():
        i=p['offset']+p['compressed']//2
        bits=values.copy()
        j=8*i
        if j<30*512*28:
            bits[:30,2048:].flat[j]^=1
        else:
            bits[30:].flat[j-30*512*28]^=1
        test=logical(bits)[PREFIX:PREFIX+8*n]
        altered=np.packbits(test,bitorder='little').tobytes()
        check(altered==payload[:i]+bytes([payload[i]^1])+payload[i+1:])
        damaged+=fail(Archive,bits.tobytes())
        sections+=fail(expand,altered,table)
    issues=0
    for variant in (small,raw[:-1],raw+b'\0',bytes([2])+raw[1:],
                    bytes([raw[0]^1])+raw[1:],raw[:-1]+bytes([1])):
        issues+=fail(Archive,variant)
    structure=fail(expand,payload[:-1],table)+fail(expand,payload+b'\0',table)
    for key,value in (('offset',1),('bytes',1),('raw','0'*64)):
        t={k:v.copy() for k,v in table.items()}
        t['lease'][key]=value
        structure+=fail(expand,payload,t)
    return dict(globalDamage=damaged,sectionDamage=sections,streamFormat=issues,structure=structure)


def cold_damage(folder,compiler):
    # These only touch copies in a new temporary directory. Each check starts
    # a new interpreter and must stop before loading any application module.
    failures=0
    for name in expected():
        source=folder/name
        before=source.read_bytes()
        source.unlink()
        for test in (None,bytes([before[0]^1])+before[1:]):
            if test is not None:
                put(folder,name,test)
            process=subprocess.run([sys.executable,'-IB','consumer.py',str(compiler.resolve())],
                                   cwd=folder,env=dict(PATH=os.environ['PATH'],TMPDIR=str(folder)),
                                   capture_output=True)
            check(process.returncode==42 and not process.stdout and not process.stderr)
            failures+=1
        source.write_bytes(before)
    return failures


def original_check(out,main):
    manifest=json.loads(verified_source(main,LEASE+'/MANIFEST.json',DELIVERY))
    item=next(x for x in manifest['files'] if x['path']=='artifact_consumer.json')
    gold=verified_source(main,LEASE+'/'+item['path'],item['sha256'])
    check(out['reference']==json.loads(gold))


def run(folder,main,compiler,hia,only=False):
    raw=(folder/'read10.u8').read_bytes()
    tiny=(folder/'read05.u8').read_bytes()
    for tag,b in (('10',raw),('05',tiny)):
        record=json.loads((STEM/'joint_scale'/('PROJECT_'+tag+'.json')).read_bytes())
        check(sha(b)==record['target']==record['expected'] and len(b)==record['bits'])
        check(record['min_score']>.9 and record['illegal_peak']<.01)
    arch=Archive(raw)
    a=np.frombuffer(tiny,'u1').reshape(30,2048,28)
    check(np.array_equal(a,np.frombuffer(raw,'u1').reshape(SHAPE)[:30,:2048]))
    check(sha(np.concatenate((a[:24,:1024].ravel(),a[:24,1024:].ravel(),a[24:].ravel())).tobytes())==arch.shared)
    measures=damage(raw,tiny)
    with TemporaryDirectory(dir=HERE/'.scratch') as tmp:
        cold=Path(tmp)/'recovered'
        stage(cold,main,hia,arch)
        measures['missingOrChangedFiles']=cold_damage(cold,compiler)
        recovered=launch(cold,compiler)
        original_check(recovered,main)
        if only:
            return recovered
        direct=Path(tmp)/'reference'
        stage(direct,main,hia,None)
        for name in expected():
            check((cold/name).read_bytes()==(direct/name).read_bytes())
        reference=launch(direct,compiler)
        check(reference==recovered)
    return dict(archive=arch.image,smaller=sha(tiny),shared=arch.shared,
                packed=arch.packed,partCount=len(arch.parts),
                restoredBytes=sum(map(len,arch.parts.values())),
                compressedBytes=sum(x['compressed'] for x in catalog()['archive'].values()),
                roleBytes=sum(map(len,arch.lexical.values())),
                byteChecks=len(expected()),directComparison=True,
                digests=expected(),damage=measures,consumer=recovered)


def cli():
    if not __debug__:
        raise RuntimeError('assertions required')
    p=argparse.ArgumentParser()
    for arg in ('joint','source','compiler'):
        p.add_argument(arg,type=Path)
    p.add_argument('--hia',type=Path)
    p.add_argument('--recovered-only',action='store_true')
    args=p.parse_args()
    hia=args.hia
    if hia is None:
        hia=next((d for d in HERE.parents if (d/Q24[0]).is_file()),None)
    if hia is None:
        raise ValueError('supply the local HIA Q24 root using --hia')
    (HERE/'.scratch').mkdir(exist_ok=True)
    result=run(args.joint,args.source,args.compiler,hia,args.recovered_only)
    print(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2))


if __name__=='__main__':
    cli()
