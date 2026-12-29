"""Bind reviewed video sources to real decoded pixels; no model execution."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import time
import traceback

ROOT=Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
SOURCE=ROOT/'natural_inputs/video_prediction'
PRIVATE=ROOT.parent/'private-inputs'
OUT=PRIVATE/'davis-rgb32-subset-20261229-v1'
CANDIDATE_SHA='8dc72c2671d8ca4cdfc9384d4a053b06be5fef5cc79d66f72c811ba5c750b3c1'
PILLOW_OVERLAY=ROOT/'pillow-overlay-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def main():
    started=time.monotonic();OUT.mkdir(parents=True,exist_ok=False)
    receipt=dict(schema='hepta.davis-rgb32-prepare-readback.v1',completed=False,
        source_candidate_sha256=CANDIDATE_SHA,driver_sha256=sha(Path(__file__).read_bytes()),
        pixels_synthetic=False,models_trained=False,torch_imported=False)
    try:
        candidate_raw=(SOURCE/'VIDEO_SOURCE_CANDIDATE.json').read_bytes()
        if sha(candidate_raw)!=CANDIDATE_SHA:raise ValueError('reviewed source candidate changed')
        candidate=json.loads(candidate_raw);verified={}
        for name,pin in candidate['files'].items():
            raw=(SOURCE/name).read_bytes()
            if len(raw)!=pin['bytes'] or sha(raw)!=pin['sha256']:raise ValueError('frozen source changed: '+name)
            verified[name]=pin['sha256']
        sys.path.insert(0,str(PILLOW_OVERLAY))
        import PIL
        from PIL import Image
        if PIL.__version__!='13.0.0' or PILLOW_OVERLAY not in Path(PIL.__file__).resolve().parents:
            raise ValueError('frozen isolated Pillow overlay required')
        api=runpy.run_path(str(SOURCE/'video_data.py'))
        archive=OUT/'video_subset.zip'
        result=api['prepare'](PRIVATE/'davis-selected-jpegs-20261229-v1',
            PRIVATE/'davis-capture-plan-20261229-v1/CAPTURE_PLAN.json',
            PRIVATE/'davis-selected-jpegs-20261229-v1/FETCH_RECEIPT.json',archive,'13.0.0')
        (OUT/'PREPARE_RESULT.json').write_bytes(canonical(result))
        (OUT/'SUBSET_MANIFEST.json').write_bytes(canonical(result['manifest']))
        manifest,payload=api['load_subset'](archive,result['archive_sha256'])
        if canonical(manifest)!=canonical(result['manifest']):raise ValueError('canonical preparation/readback mismatch')
        if sum(len(value) for value in payload.values())!=589824:raise ValueError('192 actual RGB32 frames required')
        if 'torch' in sys.modules:raise ValueError('data preparation unexpectedly imported Torch')
        summary={key:{field:value[field] for field in ('captures','frames','shape','windows','files')}
            for key,value in manifest['splits'].items()}
        receipt.update(completed=True,archive_path=str(archive),archive_bytes=archive.stat().st_size,
            archive_sha256=sha(archive.read_bytes()),manifest_sha256=sha((OUT/'SUBSET_MANIFEST.json').read_bytes()),
            prepare_result_sha256=sha((OUT/'PREPARE_RESULT.json').read_bytes()),pillow=PIL.__version__,
            pillow_path=str(Path(PIL.__file__).resolve()),pillow_overlay_used=True,readonly_torch_environment_modified=False,
            all_192_original_jpeg_sha_and_crc_rechecked=True,all_192_jpeg_pixels_fully_decoded=True,
            all_192_resized_rgb8_sha_readback_checked=True,canonical_manifest_roundtrip=True,
            source_identities=verified,splits=summary)
    except Exception as error:
        receipt.update(error=type(error).__name__+': '+str(error))
        (OUT/'failure.traceback.log').write_text(traceback.format_exc())
    receipt['elapsed_seconds']=time.monotonic()-started
    path=OUT/'PREPARE_READBACK_RECEIPT.json';path.write_bytes(canonical(receipt))
    print(json.dumps(dict(path=str(path),sha256=sha(path.read_bytes()),receipt=receipt)),flush=True)
    raise SystemExit(0 if receipt['completed'] else 1)


if __name__=='__main__':
    main()
