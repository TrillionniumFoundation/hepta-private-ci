"""Create-only root metadata serializer; never imports a numerical module."""
from pathlib import Path
import argparse
import os
import sys
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / 'source'))
import ld_contract as C
from ld_io import need, inventory, read, parse, pin, canonical


def put(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        view = memoryview(raw)
        while view:
            n = os.write(fd, view); need(n > 0, 'Complete metadata write'); view = view[n:]
        os.fsync(fd)
    finally:
        os.close(fd)
    need(read(path, 8 << 20) == raw, 'Whole create-only metadata readback')


def main():
    parser = argparse.ArgumentParser()
    for key in ('source-root', 'source-sha', 'actual-inputs', 'python', 'metadata-output', 'run-output'):
        parser.add_argument('--' + key, required=True)
    args = parser.parse_args()
    source = Path(args.source_root); own = inventory(source, args.source_sha)
    need(source / 'BUILD_BINDING.py' == Path(__file__).resolve(), 'Actual frozen metadata builder')
    raw = read(args.actual_inputs, 8 << 20); actual = parse(raw)
    fields = {'schema', 'execution_authorized', 'unit_id', 'idempotency_key',
        'same_point_root', 'same_point_source_manifest_sha256', 'sampler_root',
        'sampler_source_manifest_sha256', 'forward_source_root', 'forward_source_manifest_sha256',
        'current_environment', 'forward', 'checkpoint', 'entropy'}
    need(type(actual) is dict and set(actual) == fields and actual['execution_authorized'] is True
         and actual['schema'] == C.PROFILE + '.binding' and actual['unit_id'] in C.UNITS
         and actual['same_point_source_manifest_sha256'] == C.SAME_POINT_SHA
         and actual['forward_source_manifest_sha256'] in C.FORWARD_SOURCES
         and actual['sampler_source_manifest_sha256'] == C.SAMPLER_SHA
         and type(actual['idempotency_key']) is str and actual['idempotency_key'].startswith(C.KEY_PREFIX),
         'Root explicitly supplied this new invocation and actual source identities; no default PASS')
    entropy = actual['entropy']
    need(type(entropy) is dict and entropy.get('kind') in ('fixed_caller_words', 'os_urandom'),
         'Explicit two-step entropy source')
    if entropy['kind'] == 'fixed_caller_words':
        need(set(entropy) == {'kind', 'action_u128be', 'event_u128be', 'text_u128be'}
             and all(type(entropy[k]) is list and len(entropy[k]) == 2
                     for k in ('action_u128be', 'event_u128be')), 'Two exact fixed slot arrays')
        for word in (*entropy['action_u128be'], *entropy['event_u128be'], entropy['text_u128be']):
            need(type(word) is str and len(word) == 32 and bytes.fromhex(word).hex() == word,
                 'Canonical complete fixed word, including unused future slots')
    else:
        need(set(entropy) == {'kind'}, 'No invented OS seed or future draw')
    # This is a metadata transfer, not normal/source/scientific admission. The
    # runner reopens all originals, complete archives and typed graphs itself.
    for key in ('current_environment', 'checkpoint'):
        need(type(actual[key]) is dict and set(actual[key]) == {'path', 'bytes', 'sha256'},
             'A real original descriptor, not an empty future slot: ' + key)
    need(type(actual['forward']) is dict and set(actual['forward']) ==
         {'job_id', 'normal', 'unit_binding', 'receipt', 'archive'}, 'Existing completed-unit input ABI')
    need(type(actual['forward']['normal']) is dict and set(actual['forward']['normal']) ==
         {'request', 'start', 'status', 'logs'}, 'Four complete actual F control originals')
    for row in (*actual['forward']['normal'].values(), actual['forward']['unit_binding'],
                actual['forward']['receipt'], actual['forward']['archive']):
        need(type(row) is dict and set(row) == {'path', 'bytes', 'sha256'}
             and type(row['path']) is str and type(row['bytes']) is int
             and type(row['sha256']) is str, 'Actual full original descriptor; no future result')
    for key in ('same_point_root', 'sampler_root', 'forward_source_root'):
        need(type(actual[key]) is str and Path(actual[key]).is_absolute(), 'Explicit existing source locator')
    out = Path(args.metadata_output); run = Path(args.run_output); python = Path(args.python)
    need(out.is_absolute() and out.resolve() == out and not out.exists()
         and run.is_absolute() and run.resolve() == run and not run.exists()
         and python.is_absolute() and python.exists(), 'New metadata/run namespaces and real interpreter')
    out.mkdir(mode=0o700)
    fd = os.open(out.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    body = canonical(actual); bp = out / 'BINDING.json'; put(bp, body)
    request = {'host': 'desktop', 'executable': str(python), 'cwd': str(out),
        'args': ['-I', '-B', '-u', str(source / 'ENTRY.py'), '--source-sha', args.source_sha,
                 '--binding', str(bp), '--binding-sha', pin(body)['sha256'], '--output', str(run)],
        'idempotency_key': actual['idempotency_key'], 'timeout_seconds': C.NORMAL_WALL,
        'cpu_quota_percent': 100, 'memory_max_bytes': C.ADDRESS_SPACE, 'nice': 15}
    put(out / 'NORMAL_REQUEST.json', canonical(request))
    put(out / 'ROOT_INPUTS.original.json', raw)
    put(out / 'RESULT.json', canonical({'schema': C.PROFILE + '.metadata-only', 'passed': True,
        'binding': {'path': str(bp), **pin(body)}, 'normal_request': pin(canonical(request)),
        'source_manifest': own['manifest'], 'F_or_scientific_execution_by_this_builder': False,
        'normal_or_complete_evidence_pass_was_not_invented': True}))
    fd = os.open(out, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)
    print(canonical({'metadata_written': True, 'new_science_calls': 0, 'output': str(out)}).decode())


if __name__ == '__main__':
    main()
