"""Package separately qualified original and actual saved growth models for GPU inference."""
import itertools
import json
import math
from pathlib import Path
import shutil
import sys
import zipfile

HERE=Path(__file__).resolve().parent


def main(root):
    bindings=json.loads((root/'BINDINGS.json').read_text())
    sys.path.insert(0,bindings['frozen_repository'])
    from native_loader import sha
    from runtime import load_chain
    from provider import canonical
    original=json.loads(Path('/tmp/hcsn_85cbbb4d4f72/qualification_v3/gpu-input.json').read_text())
    refs=json.loads((root/'CPU_REFERENCES.json').read_text())
    target=root/'gpu_bundle'
    target.mkdir()
    models=load_chain(root,bindings,'scope:gpu',None)
    growth=[]
    for stage in (1,2):
        growth.append(dict(stage=stage,source_model_id=bindings['models'][stage]['source_model_id'],
            runtime_cpu_model_id=models[stage].model_id,runtime_hia_model_id=bindings['models'][stage]['runtime_model_id'],
            weights=models[stage].weights.tolist(),cases=[c for c in refs if c['stage']==stage]))
    boundaries=[dict(age=a,remaining=1.,cost=c,expected=[a>2.,c>1.])
                for a,c in itertools.product((math.nextafter(2.,0.),2.,math.nextafter(2.,math.inf)),
                                            (math.nextafter(1.,0.),1.,math.nextafter(1.,math.inf)))]
    (target/'GPU_INPUT.json').write_bytes(canonical(dict(original_input=original,growth_models=growth,metadata_boundaries=boundaries)))
    shutil.copyfile(HERE/'gpu_growth_qualify.py',target/'gpu_growth_qualify.py')
    shutil.copyfile(HERE/'provider.py',target/'provider.py')
    shutil.copyfile(Path(bindings['frozen_repository'])/'tools/hcsn/stem_cell_20261229/gpu_qualify.py',target/'frozen_gpu.py')
    names=['GPU_INPUT.json','gpu_growth_qualify.py','provider.py','frozen_gpu.py']
    manifest=dict(schema='hepta.hcsn.growth-runtime.gpu-manifest.v1',inputs={n:sha(target/n) for n in names},
        local_runtime_protocol_sha256=sha(root/'PROTOCOL.json'),budgets=dict(float64=1e-10,float32=3e-5),
        optimizer_steps=0,backward_calls=0,metadata_threshold_dtype='float64 on GPU for both dynamics dtypes')
    (target/'GPU_MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    archive=root/'GPU_INPUT_BUNDLE.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name in names+['GPU_MANIFEST.json']:z.write(target/name,name)
    print(json.dumps(dict(bundle=str(archive),bytes=archive.stat().st_size,sha256=sha(archive))))


if __name__=='__main__':main(Path(sys.argv[1]).resolve())
