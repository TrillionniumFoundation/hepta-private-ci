"""Freeze original177 root targets and regeneration identities; no weight fit."""
import os
for key in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key] = '1'
os.sched_setaffinity(0,{max(os.sched_getaffinity(0))})
from pathlib import Path
from fractions import Fraction as F
import gzip
import hashlib
import json
import resource
import signal
import time
import zipfile
import common as c
import root_eval

HERE = Path(__file__).resolve().parent
OUT = HERE/'qp_development_preparation_v1'
SAFE = HERE.parent/'wsp_safe_ray_r2_20261222_a467'


def compact(value):
    return (json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)+'\n').encode()


def save(name,value):
    raw = value if isinstance(value,bytes) else compact(value)
    assert len(raw)<=4*1024**2
    with (OUT/name).open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return c.pin(raw)


def main():
    OUT.mkdir(exist_ok=False)
    prep = dict(schema='hepta-root-QP-original177-preparation-v1',new_worlds=0,
        parameter_updates=0,production_adoption=False,source=c.pin(Path(__file__).read_bytes()),
        inputs={str(p):c.pin(p.read_bytes()) for p in [HERE/'PROTOCOL.json',
            HERE/'INPUT_MANIFEST.json',HERE/'AUDIT_INPUT_MANIFEST.json',
            SAFE/'PROTOCOL.json',SAFE/'run_v1/RESULT.json',
            SAFE/'run_v1/BAD_learned.u8.gz',SAFE/'run_v1/BAD_independent.u8.gz']},
        root_selection='all legal root/action pairs with strictly positive exact parent advantage in both laws; original177 only',
        both_laws_are_development_labels=True,forbidden=['historical confirmation cohorts','Pocket future226','new confirmation1024'],
        caps=dict(CPU_soft=45,CPU_hard=46,wall=60,AS_bytes=1024**3,output_bytes=4*1024**2))
    save('PREPARATION_PROTOCOL.json',prep)
    start,cpu=time.monotonic(),time.process_time()
    resource.setrlimit(resource.RLIMIT_CPU,(45,46))
    resource.setrlimit(resource.RLIMIT_AS,(1024**3,1024**3))
    def timeout(*args):raise TimeoutError('preparation wall60')
    signal.signal(signal.SIGALRM,timeout);signal.alarm(60)
    p=c.load(HERE/'PROTOCOL.json')
    data=c.load_inputs(p)
    index=c.load(HERE/'AUDIT_INPUT_MANIFEST.json')
    assert len(index['cases'])==177
    bad={law:c.np.frombuffer(gzip.decompress((SAFE/'run_v1'/('BAD_'+law+'.u8.gz')).read_bytes()),dtype='u1').reshape(76984,6) for law in ('learned','independent')}
    reader=data['mc'].Reader(p['archive_path'],index)
    cases,targets=[],[]
    offset=0
    exact_root_Qs=0
    for case in index['cases']:
        reader.clear_world_cache()
        world=reader.json(case['world']);n=case['states']
        old_actions=data['actions'][offset:offset+n]
        assert old_actions.tobytes()==reader.raw(case['baselines']['e6']['actions'])
        root_adv={}
        for lawname in ('learned','independent'):
            raw=world['raw_laws'][lawname]
            law=data['core'].parse_law(raw,world['states'],world['masks'])
            law=data['graph'].posterior_canonical(law,list(map(F,raw['posterior'])))
            values=list(map(F,reader.json(case['baselines']['e6']['canonical'][lawname])['values_exact']))
            root_adv[lawname]={}
            for a in range(6):
                if not law['masks'][0][a]:continue
                q=root_eval.q_value(law,values,0,a,data['core'].bounded)
                adv=q-values[0];root_adv[lawname][a]=adv
                assert bool(bad[lawname][offset,a])==(adv<0)
                if a==old_actions[0]:assert adv==0
                exact_root_Qs+=1
        case_row=dict(name=case['name'],split=case['split'],states=n,start=offset,
            public=world['public'],world_compact=c.pin(compact(world)),
            hidden48=c.pin(data['H'][offset:offset+n,:48].astype('<f8').tobytes()),
            parent_out=c.pin(data['out'][offset:offset+n].astype('<f8').tobytes()),
            parent_actions=c.pin(old_actions.tobytes()),
            legal=c.pin(data['legal'][offset:offset+n].astype('u1').tobytes()),
            root_advantage={l:{str(a):str(v) for a,v in values.items()} for l,values in root_adv.items()})
        cases.append(case_row)
        for a in sorted(root_adv['learned']):
            if all(root_adv[l][a]>0 for l in root_adv):
                targets.append(dict(name=case['name'],root_index=offset,target=a,
                    exact_advantages={l:str(root_adv[l][a]) for l in root_adv}))
        offset+=n
    assert offset==76984
    reader.assert_stable()
    reads=sorted(set(data['input_reads'])|set(reader.read_files))
    reader.close()
    package=dict(schema='hepta-root-QP-original177-data-v1',worlds=177,states=76984,
        radius=p['radius'],cases=cases,targets=targets,both_laws_development=True,
        old_preparation_protocol=c.pin((OUT/'PREPARATION_PROTOCOL.json').read_bytes()))
    save('DEVELOPMENT177.json',package)
    save('INPUT_READS.json',reads)
    for law in bad:save('BAD_'+law+'.u8.gz',(SAFE/'run_v1'/('BAD_'+law+'.u8.gz')).read_bytes())
    parent=c.np.column_stack((data['network']['w2'][:3],data['network']['b2'][:3])).astype('<f8')
    save('PARENT_THETA147.f64le',parent.tobytes())
    result=dict(completed=True,new_worlds=0,confirmation_worlds_read=0,parameter_updates=0,
        cached_parent_head_rows=76984,root_exact_Qs=exact_root_Qs,targets=len(targets),
        target_worlds=len({x['name'] for x in targets}),CPU_seconds=time.process_time()-cpu,
        wall_seconds=time.monotonic()-start,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    save('PREPARATION_RESULT.json',result)
    target=OUT/'QP_DEVELOPMENT177.private.zip'
    with zipfile.ZipFile(target,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for item in sorted(OUT.iterdir()):
            if item.is_file() and item!=target:z.write(item,item.name)
    result['bundle']=dict(file=str(target),**c.pin(target.read_bytes()))
    print(json.dumps(result))


if __name__=='__main__':main()
