"""Feature reproduction with and without selected NumPy dispatch paths."""
from pathlib import Path
import os,sys,json,subprocess
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
def probe():
    import numpy as np
    from numpy._core._multiarray_umath import __cpu_features__
    from run_stem import ENGINE,Offline,opt,unpack,demo
    from hashlib import sha256
    require=lambda k:sha256(k.tobytes()).hexdigest()
    if opt.identity()!=json.loads((ENGINE/'optical/LOCK.json').read_bytes()):
        raise ValueError('environment differs from lock')
    target=json.loads((ENGINE/'optical/RESULTS.json').read_bytes())['fields']['inherited_clock']['key_fingerprint']
    ph=opt.PenHead.load(ENGINE/'weights/paired.npz')
    image,labels=opt.rasterize(opt.recover(ph)[0],ph.labels)
    a=opt.embed(unpack((ENGINE/'standalone/keys.i8.z').read_bytes()),'clock')
    b=opt.embed(image,'clock')
    result=opt.fingerprint(a,b,labels)
    metrics=dict(avx512=bool(__cpu_features__['AVX512_SKX']),actual=result,expected=target,
        raster=require(image),labels=require(labels),corpus=require(a),templates=require(b),
        matrices=[list(z.shape) for z in (a,b)],accepted=result==target)
    try:
        got={mode:demo(Offline(mode))['rows'] for mode in ('inherited','balanced')}
        if result!=target:
            raise ValueError('accepted mismatch')
        metrics.update(demo=got)
    except ValueError as e:
        if result==target or str(e)!='optical address mismatch':
            raise
        metrics.update(refusal=str(e))
    return metrics

def run():
    policies={'normal':'','no_512':'AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL,AVX512_SPR',
              'no_256_512':'AVX2,FMA3,AVX512F,AVX512CD,AVX512_SKX,AVX512_CLX,AVX512_CNL,AVX512_ICL,AVX512_SPR'}
    results={}
    for name,policy in policies.items():
        env={**os.environ,'NPY_DISABLE_CPU_FEATURES':policy}
        if not policy:
            del env['NPY_DISABLE_CPU_FEATURES']
        x=subprocess.run([sys.executable,'-B',str(Path(__file__).resolve()),'probe'],
                         env=env,capture_output=True,check=True,timeout=75)
        results[name]=json.loads(x.stdout)
    return dict(runs=results,authority='DENY_ALL',external_actions=0,executed=False)
if __name__=='__main__':
    print(json.dumps(probe() if sys.argv[1:] else run(),sort_keys=True,indent=1))
