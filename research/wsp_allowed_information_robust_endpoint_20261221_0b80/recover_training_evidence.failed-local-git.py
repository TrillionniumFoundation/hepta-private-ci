"""Read pinned historical Git objects and calibration records; no model execution."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

ROOT = Path(__file__).resolve().parent
REPO = Path('/workspace/scratch/282018167c22/hepta-private-ci')

def main():
    wall, cpu = time.monotonic(), time.process_time()
    parts = json.loads((ROOT/'source/JOINT_TRAINING_PARTS.json').read_text())
    index = json.loads((ROOT/'source/JOINT_TRAINING_ARCHIVE.json').read_text())
    want = {r['path']: r for r in index['member_files']}
    combined = bytearray()
    receipts = []
    env = {**os.environ, 'GIT_NO_LAZY_FETCH': '1'}
    for r in parts['parts']:
        proc = subprocess.run(['git', '-C', str(REPO), 'cat-file', 'blob', r['git_blob_sha']],
                              capture_output=True, check=True, env=env)
        raw = proc.stdout
        assert len(raw) == r['bytes']
        actual = hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        assert actual == r['git_blob_sha']
        combined.extend(raw)
        receipts.append({'git_blob': actual, 'bytes': len(raw)})
    assert len(combined) == parts['archive_bytes']
    assert hashlib.sha256(combined).hexdigest() == parts['archive_sha256'] == index['sha256']
    archive = ROOT/parts['archive']
    with archive.open('xb') as f:
        f.write(combined)
    selected, checked = [], 0
    destination = ROOT/'original_training'
    destination.mkdir(exist_ok=False)
    with tarfile.open(fileobj=io.BytesIO(combined), mode='r:gz') as tf:
        for member in tf:
            if member.isdir():
                continue
            assert member.isfile(), member.name
            name = member.name.removeprefix('./')
            r = want.pop(name)
            raw = tf.extractfile(member).read()
            assert len(raw) == r['bytes'] and hashlib.sha256(raw).hexdigest() == r['sha256']
            checked += 1
            keep = name == 'MODEL_FREEZE.json' or name == 'fit_53/data/fit_53_data.json'
            keep = keep or name.startswith('fit_53/data/calibration_seed53/')
            keep = keep or name in ('fit_53/model_renewal/COMPLETE.json', 'fit_53/model_renewal/STARTED.json', 'fit_53/model_renewal/model.json')
            if keep:
                target = destination/name
                assert '..' not in Path(name).parts and not Path(name).is_absolute()
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as f:
                    f.write(raw)
                selected.append(r)
    assert not want
    data = json.loads((destination/'fit_53/data/fit_53_data.json').read_text())
    calibration = data['calibration']
    counts = [[0, 0], [0, 0]]
    for row in calibration['rows']:
        counts[row['symbol']][row['observation']] += 1
        packet_path = destination/'fit_53/data/calibration_seed53'/Path(row['path']).name
        packet_bytes = packet_path.read_bytes()
        assert hashlib.sha256(packet_bytes).hexdigest() == row['payload_sha256']
        packet = json.loads(packet_bytes)
        assert packet['symbols'][0] == row['symbol']
    assert counts == calibration['counts']
    decoded = [[(v+.5)/(sum(row)+1.) for v in row] for row in counts]
    assert decoded == calibration['confusion'] == data['confusion']
    checkpoint = json.loads((ROOT/'CHECKPOINT_METADATA.json').read_text())
    assert decoded == checkpoint['confusion']
    original_model = json.loads((destination/'fit_53/model_renewal/model.json').read_text())
    assert original_model['confusion'] == decoded
    summary = {'schema':'hepta.wsp.allowed-domain.original-training-recovery.v1',
               'source_ref':'36e9ddd099e09688593bccf2c32d1dfabc39ac99',
               'archive_publication_ref':'5b69a046d886cf4c2a73c50e58197360ea15d8f5',
               'archive_sha256':parts['archive_sha256'], 'archive_bytes':len(combined),
               'part_identity':receipts, 'all_member_hashes_verified':checked,
               'retained_members':selected, 'calibration_counts':counts,
               'calibration_rows':len(calibration['rows']), 'calibration_split':calibration['split'],
               'calibration_confusion':decoded, 'calibration_point_matches_E6':True,
               'content_setup':data['content_setup'],
               'model_forwards':0,'dp_calls':0,'training_steps':0,'new_samples':0,
               'decoder_predictions_rerun':False,
               'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.monotonic()-wall}
    (ROOT/'TRAINING_RECOVERY.json').write_text(json.dumps(summary,indent=2,sort_keys=True)+'\n')
    (ROOT/'CALIBRATION_RECORDS.json').write_text(json.dumps(calibration,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:summary[k] for k in ('all_member_hashes_verified','calibration_counts','calibration_rows','calibration_point_matches_E6','cpu_seconds','wall_seconds')}))

if __name__ == '__main__':
    main()
