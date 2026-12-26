"""Read a pinned Git snapshot directly. Binary payloads included."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
BASE = '03d4c78009b7bf05cb228671362ca09264eb29a2'
ROOT = HERE.parents[3]
TERMS = {
    'stem': rb'MultimodalStem|ModalityProjector|SharedEncoderDriver',
    'recursion': rb'recursive_utility|conditional_moments|FBSDE|recursive.?NDU',
    'choice': rb'modality_portfolio|feedback_generation|resource_portfolio|output_portfolio',
    'hepta': rb'hepta[-_]neuron|hepta[-_]ndu',
    'media': rb'video|image|audio|multimodal',
    'hia': rb'\bhia\b|\.hia\b',
}


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT)


def tree(ref):
    files = {}
    for entry in git('ls-tree', '-rz', ref).split(b'\0')[:-1]:
        desc, path = entry.split(b'\t', 1)
        mode, kind, sha = desc.decode().split()
        if kind != 'blob':
            raise ValueError(path)
        files[path.decode()] = (mode, sha)
    return files


def main():
    files = tree(BASE)
    group, matches, crates = {}, {k: [] for k in TERMS}, {}
    proc = subprocess.Popen(['git','cat-file','--batch'], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, cwd=ROOT)
    seal = hashlib.sha256()
    regex = {k: re.compile(p, re.I) for k,p in TERMS.items()}
    for path, (mode, sha) in sorted(files.items()):
        proc.stdin.write(sha.encode()+b'\n')
        proc.stdin.flush()
        actual, kind, size = proc.stdout.readline().split()
        data = proc.stdout.read(int(size))
        if (sha != actual.decode() or kind != b'blob' or len(data) != int(size)
            or proc.stdout.read(1) != b'\n'
            or hashlib.sha1(b'blob '+size+b'\0'+data).hexdigest() != sha):
            raise ValueError(path)
        seal.update(f'{mode} {sha} {hashlib.sha256(data).hexdigest()} {path}\n'.encode())
        key = path.split('/')[0] if '/' in path else '(root)'
        counter = group.setdefault(key, Counter())
        counter['files'] += 1
        counter['bytes'] += len(data)
        counter['rs'] += int(path.endswith('.rs'))
        if b'\x00' not in data:
            for k,r in regex.items():
                if r.search(data):
                    matches[k].append(path)
        if re.fullmatch('codex-rs/hepta-[^/]+/Cargo.toml', path):
            doc = tomllib.loads(data.decode())
            crates[path.split('/')[1]] = sorted(d for d in doc.get('dependencies',{}) if 'hepta' in d)
    proc.stdin.close()
    if proc.wait():
        raise RuntimeError('cat-file failed')
    result = dict(base=BASE, tree=git('rev-parse',BASE+'^{tree}').decode().strip(),
        paths=len(files), distinct_blobs=len(set(v[1] for v in files.values())),
        content_manifest_sha256=seal.hexdigest(), groups=group,
        bytes=sum(v['bytes'] for v in group.values()), rust=sum(v['rs'] for v in group.values()),
        direct_hepta_dependencies=crates, matches={k:len(v) for k,v in matches.items()})
    print(result['paths'],result['bytes'],result['rust'],len(crates),result['matches'])
    if '--branches' in sys.argv:
        summaries = []
        for line in (HERE/'heads.tsv').read_text().splitlines():
            ref, name = line.split()
            other = tree(ref)
            summaries.append(dict(name=name, commit=ref, files=len(other),
               changed_paths=sum(files.get(k) != other.get(k) for k in files.keys()|other.keys()),
               relevant_paths=sum(bool(re.search('ndu|portfol|multimodal|merton|hepta-neuron', k, re.I)) for k in other)))
        (HERE/'branches.json').write_text(json.dumps(summaries, indent=1)+'\n')
    (HERE/'main.json').write_text(json.dumps(result, sort_keys=True, indent=1)+'\n')


if __name__ == '__main__':
    main()
