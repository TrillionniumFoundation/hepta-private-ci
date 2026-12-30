"""Decode only frozen JPEG members to bounded private split tensors; no model."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import resource
import time

import numpy as np
import PIL
from PIL import Image

BASE = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust')
PLAN = BASE/'private-inputs/davis-video-v2-20261229-plan-v1/CAPTURE_PLAN_V2.json'
PLAN_SHA = '7f4c7374e69d1c1e17c8f84763542c64691ff40c20672941fcb36e89c61f066f'
JPEG_ROOT = BASE/'private-inputs/davis-video-v2-20261229-complete-collection-v3'
ALLOWED_JPEG_ROOTS = (BASE/'private-inputs/davis-video-v2-20261229-jpegs-v1',
                      BASE/'private-inputs/davis-video-v2-20261229-jpegs-attempt2',
                      BASE/'private-inputs/davis-video-v2-20261229-jpegs-attempt3')
OUT = BASE/'private-inputs/davis-video-v2-20261229-rgb32-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--collection-sha256',required=True)
    args=parser.parse_args()
    os.umask(0o077)
    started = time.monotonic()
    allowed = sorted(os.sched_getaffinity(0))
    os.sched_setaffinity(0,{allowed[0]})
    resource.setrlimit(resource.RLIMIT_AS,(536870912,536870912))
    raw = PLAN.read_bytes()
    if sha(raw) != PLAN_SHA:
        raise ValueError('prepixel plan identity')
    plan = json.loads(raw)
    fetch_raw = (JPEG_ROOT/'COLLECTION_RECEIPT.json').read_bytes()
    if sha(fetch_raw)!=args.collection_sha256:
        raise ValueError('frozen completed collection identity')
    fetch = json.loads(fetch_raw)
    if (fetch['schema']!='hepta.video-v2-complete-jpeg-collection.v2'
            or len(fetch['attempt_receipts'])!=3 or fetch['original_attempts_remain_failed'] is not True):
        raise ValueError('three preserved fetch attempts required')
    if (fetch['plan_sha256']!=PLAN_SHA or fetch['completed'] is not True
            or fetch['successful_complete_jpegs']!=816 or fetch['missing_receipts']
            or fetch['member_worker_source_sha256']!='d47de73847610aa1bc960a8fcfa3a4e9bc3ae44a42a312c146962ed0e8f37ef3'):
        raise ValueError('complete frozen source fetch required')
    OUT.mkdir(mode=0o700,parents=True,exist_ok=False)
    files, inputs = {}, []
    for split,names in plan['splits'].items():
        captures = []
        for capture in names:
            frames = []
            for row in plan['captures'][capture]['frames']:
                result = fetch['results'][row['name']]
                path = Path(result['path'])
                if path not in tuple(root/capture/Path(row['name']).name for root in ALLOWED_JPEG_ROOTS):
                    raise ValueError('source file outside the three frozen attempt directories')
                blob = path.read_bytes()
                if (not result['completed'] or not result['crc32_verified']
                        or len(blob)!=result['jpeg_bytes'] or sha(blob)!=result['jpeg_sha256']):
                    raise ValueError('frozen JPEG identity: '+row['name'])
                with Image.open(io.BytesIO(blob)) as image:
                    if image.format!='JPEG' or max(image.size)>8192:
                        raise ValueError('bounded actual JPEG dimensions')
                    image.load()
                    original_size = list(image.size)
                    array = np.array(image.convert('RGB').resize((32,32),Image.Resampling.BILINEAR),dtype=np.uint8)
                if array.shape!=(32,32,3):
                    raise ValueError('RGB32 shape')
                frames.append(array)
                inputs.append(dict(capture=capture,split=split,name=row['name'],jpeg_sha256=sha(blob),
                    jpeg_bytes=len(blob),original_size=original_size,rgb32_sha256=sha(array.tobytes())))
            if len(frames)!=24:
                raise ValueError('frozen frame count')
            captures.append(np.stack(frames))
        values = np.stack(captures)
        buffer = io.BytesIO()
        np.savez_compressed(buffer,frames=values)
        data = buffer.getvalue()
        if len(data)>2*1024*1024:
            raise ValueError('private cloud input per-file cap')
        name = split+'.npz'
        with (OUT/name).open('xb') as handle:
            handle.write(data)
        if (OUT/name).read_bytes()!=data:
            raise ValueError('private split readback')
        files[name]=dict(bytes=len(data),sha256=sha(data),shape=list(values.shape),dtype='uint8',
            raw_tensor_sha256=sha(values.tobytes()),captures=len(names),windows=len(names)*17)
    if len(inputs)!=816:
        raise ValueError('full selected JPEG accounting')
    provenance=canonical(dict(schema='hepta.video-v2-pixel-source-accounting.v1',frames=inputs,
        collection_receipt_sha256=sha(fetch_raw),source_sha256=sha(Path(__file__).read_bytes()),
        pixel_operations='JPEG decode; RGB conversion; 32x32 BILINEAR; uint8; no image selection'))
    (OUT/'PIXEL_SOURCE_ACCOUNTING.json').write_bytes(provenance)
    manifest=dict(schema='hepta.video-v2-private-dataset.v1',capture_plan_sha256=PLAN_SHA,
        capture_selection_sha256=plan['selection_sha256'],splits=plan['splits'],files=files,
        collection_receipt_sha256=sha(fetch_raw),pixel_source_accounting_sha256=sha(provenance),
        preprocessor_sha256=sha(Path(__file__).read_bytes()),resize='Pillow RGB BILINEAR 32x32',
        context_frames=4,future_frames=4,windows_per_capture=17,
        test_metrics_computed=False,model_execution=False,training=False,
        elapsed_seconds=time.monotonic()-started,
        environment=dict(python=platform.python_version(),pillow=PIL.__version__,numpy=np.__version__,
            affinity=sorted(os.sched_getaffinity(0)),rlimit_as=list(resource.getrlimit(resource.RLIMIT_AS)),
            max_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
    encoded=canonical(manifest)
    with (OUT/'DATA_MANIFEST.json').open('xb') as handle:
        handle.write(encoded)
    print(json.dumps(dict(manifest_path=str(OUT/'DATA_MANIFEST.json'),manifest_bytes=len(encoded),
        manifest_sha256=sha(encoded),files=files,selected_jpegs=len(inputs),
        source_accounting_bytes=len(provenance),source_accounting_sha256=sha(provenance),
        elapsed_seconds=manifest['elapsed_seconds'],environment=manifest['environment'])),flush=True)


if __name__=='__main__':
    main()
