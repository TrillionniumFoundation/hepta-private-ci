from pathlib import Path
import ast
import gzip
import hashlib
import io
import json
import tarfile

ROOT = Path('/workspace/scratch/282018167c22')
OUT = ROOT / 'r391_dynamic_fee_source_v1'
PREFIX = 'research/ndu_completion_20261219/signed_recursive_fees_r391/source/'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def oid(raw):
    return hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()


def write(name, raw):
    with (OUT / name).open('xb') as handle:
        assert handle.write(raw) == len(raw)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n').encode()


files = {}
expected = [
    ('signed_fee_transport.py', OUT / 'signed_fee_transport.py', 8370,
     'bd2ed8fa4267073d86797a1c64f34340aa1a843c186620f8310baadd7329b7f1'),
    ('SIGNED_RECURSIVE_FEES_ZH.md', OUT / 'SIGNED_RECURSIVE_FEES_ZH.md', 9871,
     'cfa8a24a2aba78490059e9bf7ce51fa54987fccc8b2fc8c26c09aab7826542d4'),
    ('original/variance_history_types.py', ROOT / 'r388_nonlinear_source_v2/source/variance_history_types.py',
     7309, '24bc2ab572ce67d6dec2e3b047431b0c5706c515f9cedf0715dc32850e6cd97f')]
for name, path, count, digest in expected:
    raw = path.read_bytes()
    assert (len(raw), sha(raw)) == (count, digest), name
    if name.endswith('.py'):
        ast.parse(raw, filename=name)
    files[name] = raw
contract = dict(
    schema='hepta.signed-recursive-fee-source.v1', status='SOURCE_ONLY_PEER_REVIEW_PENDING',
    candidate_imported=False, candidate_calls=0, old_science_replays=0,
    h_calls=0, sqrt_calls=0, model_calls=0, provider_calls=0, budget_mutations=0,
    maximum_events_per_call=4, external_scalar_bits=256, recursive_gain_bits=8192,
    unchanged_checked_arithmetic_operation_limit_per_call=200000,
    implemented=['S2 normalized signed LP enclosure', 'S3 signed inverse-difference slopes',
                 'S4 local advantage addition', 'S5 direct STOP fee subtraction'],
    external_preconditions=['common complete payoff box and beta*span <= 1',
                            'same actual conditional law and common RHS rate',
                            'both actual inverse roots in a common derivative-bounded domain',
                            'local action advantage from the same baseline continuation',
                            'full observable-history and frozen parameter/evaluation identity',
                            'candidate physical budget, reservation and completion feasibility',
                            'actual fee attribution and conversion to declared operator units'],
    no_global_model_or_physical_fee_claim=True,
    creation_history=['first patch aborted before dispatch',
                      'second JavaScript template had a syntax error before tools',
                      'current files created successfully; no earlier candidate was executed'])
files['CONTRACT.json'] = encoded(contract)
files['PREPARE_SOURCE.py'] = Path(__file__).read_bytes()
manifest = [dict(name=n, bytes=len(b), sha256=sha(b), git_blob=oid(b)) for n, b in files.items()]
files['MANIFEST.json'] = encoded(manifest)
packet = encoded(dict(schema='hepta.signed-fee-complete-source-packet.v1',
                      files=[dict(name=n, bytes=len(b), sha256=sha(b), text=b.decode())
                             for n, b in files.items()]))
write('COMPLETE_SOURCE_PACKET.json', packet)
archive_buffer = io.BytesIO()
with gzip.GzipFile(fileobj=archive_buffer, mode='wb', mtime=0) as zipped:
    with tarfile.open(fileobj=zipped, mode='w|') as archive:
        for name, raw in files.items():
            info = tarfile.TarInfo(name)
            info.mode, info.size, info.mtime = 0o600, len(raw), 0
            archive.addfile(info, io.BytesIO(raw))
archive_raw = archive_buffer.getvalue()
with tarfile.open(fileobj=io.BytesIO(archive_raw), mode='r:gz') as archive:
    assert archive.getnames() == list(files)
    for name, raw in files.items():
        assert archive.extractfile(name).read() == raw
write('NDU_Signed_Recursive_Fee_Source_R391.private.tar.gz', archive_raw)
selected = [(n, b) for n, b in files.items() if not n.startswith('original/')]
selected.append(('COMPLETE_SOURCE_PACKET.original.json', packet))
rows = [dict(path=PREFIX+n, text=b.decode(), git_blob=oid(b)) for n, b in selected]
lines = sum(r['text'].count('\n') for r in rows)
assert lines < 500
plan = dict(label='signed_recursive_fees_source', parent='SET_CURRENT_HEAD',
            message='research: derive signed recursive NDU fee bounds and add bounded transport source',
            files=rows)
plan_raw = json.dumps(plan, ensure_ascii=False) + '\n'
write('PUBLICATION_PLAN.json', plan_raw.encode())
print(json.dumps(dict(status='SOURCE_ONLY', publication_lines=lines, plan_chars=len(plan_raw),
                      packet_bytes=len(packet), packet_sha256=sha(packet),
                      archive_bytes=len(archive_raw), archive_sha256=sha(archive_raw),
                      candidate_calls=0)))
