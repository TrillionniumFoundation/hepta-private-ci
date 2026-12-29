"""Read-only byte/CRC audit; never import project, torch, or native code."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import time
import zipfile

CONT = Path('/home/qian-qi/ndu-portfolio-ca8ebade3ce1-rust/continuation-20261229')
ACTUAL = CONT/'execution/joint_real_forward_actual_rog_v2'
PUBLIC = ACTUAL/'public_review'
WORK = ACTUAL/'joint_real_work'
DEST = CONT/'natural_inputs/joint_real_actual_review_v2'
SOURCE = 'research/ndu_portfolio_continuation_20261229/natural_inputs/joint_real_forward_v1'


def identity(path):
    digest, size = hashlib.sha256(), 0
    with path.open('rb') as handle:
        while block := handle.read(1024 * 1024):
            size += len(block)
            digest.update(block)
    return dict(bytes=size, sha256=digest.hexdigest())


def run():
    began = time.monotonic()
    qualification = json.loads((PUBLIC/'results/QUALIFICATION.json').read_bytes())
    artifacts = json.loads((ACTUAL/'ARTIFACT_REVIEW.json').read_bytes())
    frozen = json.loads((PUBLIC/'sources'/SOURCE/'transport/RUN_FREEZE_V2.json').read_bytes())
    archives, public_members, private_members = {}, {}, set()
    for label, declared in artifacts['archives'].items():
        path = Path(declared['path'])
        actual_identity = identity(path)
        assert actual_identity == {k: declared[k] for k in ('bytes', 'sha256')}
        with zipfile.ZipFile(path) as archive:
            infos = archive.infolist()
            names = [item.filename for item in infos]
            assert len(names) == len(set(names))
            assert all(not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts
                       and '\\' not in name for name in names)
            assert archive.testzip() is None
            if declared['visibility'] == 'public':
                for info in infos:
                    data = archive.read(info.filename)
                    item = dict(bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                    assert item == identity(PUBLIC/info.filename)
                    public_members[info.filename] = item
            else:
                private_members.update(names)
            archives[label] = dict(**actual_identity, visibility=declared['visibility'],
                members=len(infos), crc_passed=True,
                tensor_member_count=sum(name.endswith('.pt') for name in names),
                names=names)
    assert not (set(public_members) & private_members)
    assert {str(p.relative_to(PUBLIC)) for p in PUBLIC.rglob('*') if p.is_file()} == set(public_members)
    assert len(public_members) == 69
    inputs = {}
    old = CONT.parent/'private-inputs/completion-ndu-control-20261229-v1'
    native = CONT/'rust_finite_horizon_ndu_candidate_v1/gates_v1/retained_binary/finite_moment_ndu_probe'
    for name, record in frozen['private_inputs'].items():
        original = old/name if record['group'] == 'old' else native
        staged = WORK/'private_inputs'/record['group']/name
        originals, staged_identity = identity(original), identity(staged)
        assert originals == staged_identity == record['identity']
        inputs[name] = dict(original_path=str(original), staged_path=str(staged),
                           identity=originals, exact=True)
    fresh = WORK/'results/private_state_fixtures/resume_inputs'
    fresh_names = sorted(p.name for p in fresh.iterdir() if p.is_file())
    assert fresh_names == sorted(qualification['fresh_input_whitelist'])
    for name in fresh_names:
        assert identity(fresh/name) == frozen['private_inputs'][name]['identity']
    assert not (fresh/'text.tokens.u8').exists()
    assert not any((WORK/'results/private_state_fixtures/crash_child').glob('*.pt'))
    committed = json.loads((PUBLIC/'results/private_state_fixtures/crash_child/COMMITTED_EXIT.json').read_bytes())
    resumed = json.loads((PUBLIC/'results/private_state_fixtures/resume_child/QUALIFICATION.json').read_bytes())
    assert committed == qualification['crash'] and resumed == qualification['resume']
    report = dict(schema='hepta.independent-joint-real-byte-readback.v1', passed=True,
        archives=archives, public_members=public_members, private_inputs=inputs,
        fresh_file_names=fresh_names, crash_manual_pt_absent=True,
        embedded_crash_and_resume_exact=True, private_archives_extracted=False,
        model_calls=0, native_calls=0, science_executions=0,
        wall_seconds=time.monotonic()-began)
    DEST.mkdir(parents=True, exist_ok=True)
    path = DEST/'ARCHIVE_INPUT_READBACK_V1.json'
    data = (json.dumps(report, sort_keys=True, indent=2)+'\n').encode()
    with path.open('xb') as handle:
        handle.write(data)
    print(json.dumps(dict(path=str(path), **identity(path)), sort_keys=True))


if __name__ == '__main__':
    run()
