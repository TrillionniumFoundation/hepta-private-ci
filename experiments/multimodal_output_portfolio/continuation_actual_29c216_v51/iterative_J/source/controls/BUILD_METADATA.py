"""Create-only stdlib metadata drafts/final request; never starts a process."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import json
import os


def encode(value): return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode('ascii')
def pin(raw): return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def put(path, raw):
    path = Path(path)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            stream.write(raw); stream.flush(); os.fsync(stream.fileno())
    finally: os.close(fd)
    d = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(d)
    finally: os.close(d)
    if path.read_bytes() != raw: raise ValueError('Complete create-only metadata readback')
    return {'path': str(path), **pin(raw)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--source', required=True)
    p.add_argument('--installed-source', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--remote-output', required=True)
    p.add_argument('--review')
    a = p.parse_args(); source = Path(a.source).resolve(strict=True)
    # Only literal metadata is read. Candidate modules are never imported.
    template = json.loads((source / 'templates/BINDING.template.json').read_bytes())
    review_template = json.loads((source / 'templates/ROOT_REVIEW.template.json').read_bytes())
    mf_raw = (source / 'SOURCE_MANIFEST.json').read_bytes(); mf_sha = pin(mf_raw)['sha256']
    mf = json.loads(mf_raw)
    for name in ('templates/BINDING.template.json', 'templates/ROOT_REVIEW.template.json',
                 'templates/NORMAL_REQUEST.template.json'):
        if pin((source / name).read_bytes()) != mf['files'][name]: raise ValueError('Frozen template original')
    target = Path(a.output)
    if not target.is_absolute() or target.resolve() != target or target.exists(): raise ValueError('New metadata directory')
    remote = PurePosixPath(a.remote_output)
    installed = PurePosixPath(a.installed_source)
    expected_root = PurePosixPath(template['output_root']).parent
    if (str(remote) != a.remote_output or not remote.is_absolute() or '..' in remote.parts
            or remote.parent != expected_root or str(installed) != a.installed_source
            or installed != expected_root / 'source_package'):
        raise ValueError('Explicit new remote metadata directory and fixed installed source path')
    target.mkdir(mode=0o700)
    for d in (target, target.parent):
        fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY)
        try: os.fsync(fd)
        finally: os.close(fd)
    template['source_manifest_sha256'] = mf_sha
    template['root_review'] = {'path': str(remote / 'ROOT_REVIEW.json'), 'bytes': None, 'sha256': None}
    review_template['source_manifest_sha256'] = mf_sha
    domain = {k: v for k, v in template.items() if k != 'root_review'}
    review_template['input_identity'] = hashlib.sha256(json.dumps(domain,
        sort_keys=True, separators=(',', ':'), allow_nan=False).encode('ascii')).hexdigest()
    if a.review is None:
        put(target / 'BINDING.DRAFT.json', encode(template))
        put(target / 'ROOT_REVIEW.DRAFT.json', encode(review_template))
        print(json.dumps({'stage': 'DRAFT_ONLY', 'review_flags_automatically_set': False,
                          'source_manifest_sha256': mf_sha}, sort_keys=True))
        return
    review_path = Path(a.review)
    raw_review = review_path.read_bytes(); review = json.loads(raw_review)
    flags = tuple(k for k, v in review_template.items() if v is False and k not in
                  ('new_targets_authorized', 'external_model_adoption_authorized'))
    if (review['source_manifest_sha256'] != mf_sha
            or review['input_identity'] != review_template['input_identity']
            or review.get('schema') != review_template['schema']
            or review.get('global_first_run_assertion') is not None
            or review.get('new_targets_authorized') is not False
            or review.get('external_model_adoption_authorized') is not False
            or any(review.get(k) is not True for k in flags)):
        raise ValueError('Root must supply its actual completed review')
    put(target / 'ROOT_REVIEW.json', raw_review)
    template['root_review'] = {'path': str(remote / 'ROOT_REVIEW.json'), **pin(raw_review)}
    binding_raw = encode(template)
    local_binding = put(target / 'ROOT_BINDING.json', binding_raw)
    bound = {'path': str(remote / 'ROOT_BINDING.json'), **pin(binding_raw)}
    normal = json.loads((source / 'templates/NORMAL_REQUEST.template.json').read_bytes())
    normal['args'] = ['-I', '-B', '-u', str(installed / 'source/run_once.py'),
        '--root', str(installed), '--source-sha', mf_sha, '--binding', bound['path'],
        '--binding-sha', bound['sha256'], '--output', template['output_root']]
    put(target / 'NORMAL_REQUEST.json', encode(normal))
    print(json.dumps({'passed': True, 'binding': bound, 'local_binding': local_binding,
        'normal_path': str(target / 'NORMAL_REQUEST.json'), 'remote_metadata_root': str(remote),
        'transport_performed': False, 'scientific_calls': 0}, sort_keys=True))


if __name__ == '__main__': main()
