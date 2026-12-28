"""Scan all blobs in a pinned Git tree without evaluating repository sources."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

PIN = '7f467abbd6d64bf4c939010d2f0863499f3fd09c'
ROOT = 'c1a92fcea5de36ea6e9cfb6a424f285c4981d42f'
PATTERNS = {
    'spikes': rb'hcsn|rrsnn|spiking|spike[_ -]?(time|rate|train)|integrate.and.fire',
    'first_passage': rb'first[_ -]?passage|smooth[_ -]?past|free[_ -]?boundary|he[_ -]?xiong',
    'finance': rb'rollover[_ -]?risk|equity[_ -]?value|default[_ -]?risk|call[_ -]?(and[_ -]?)?put',
    'editing': rb'weight[_ -]?(edit|space|patch|artifact)|alphaedit|memit|knowledge[_ -]?edit',
    'neuron': rb'hepta[_ -]?neuron|neuron[_ -]?cell|neural[_ -]?circuit',
    'runtime': rb'colab|kaggle|hepta[_ -]?compute|\bhia\b|hia[_-](core|artifact|native)',
    'encoder': rb'multimodal[_ -]?stem|shared[_ -]?encoder|surrogate[_ -]?gradient',
}


def scan(folder, ref=PIN):
    def git(*args):
        return subprocess.check_output(['git', '-C', folder, *args])

    tree = git('rev-parse', ref+'^{tree}').strip().decode()
    if ref == PIN and tree != ROOT:
        raise ValueError(tree)
    rows = git('ls-tree', '-rlz', '--full-tree', ref).split(b'\0')
    patterns = {k: re.compile(p, re.I) for k, p in PATTERNS.items()}
    stats, volumes = Counter(), Counter()
    hits = {k: [] for k in patterns}
    counts = Counter()
    all_blobs = hashlib.sha256()
    with subprocess.Popen(['git', '-C', folder, 'cat-file', '--batch'],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        for row in rows:
            if not row:
                continue
            meta, path = row.split(b'\t', 1)
            _, kind, digest, size = meta.split()
            if kind != b'blob':
                raise ValueError(kind)
            child.stdin.write(digest+b'\n')
            child.stdin.flush()
            if child.stdout.readline().split() != [digest, kind, size]:
                raise ValueError(path)
            data = child.stdout.read(int(size))
            if child.stdout.read(1) != b'\n' or hashlib.sha1(b'blob '+size+b'\0'+data).hexdigest().encode() != digest:
                raise ValueError(path)
            all_blobs.update(path+b'\0'+digest+b'\n')
            stats['files'] += 1
            stats['bytes'] += len(data)
            volumes[path.split(b'/', 1)[0].decode()] += 1
            if b'\x00' in data:
                stats['nul_bytes_present'] += 1
                continue
            stats['scanned'] += 1
            for k, regex in patterns.items():
                if regex.search(data):
                    hits[k].append(path.decode())
                    counts[path.decode()] += 1
        child.stdin.close()
        if child.wait():
            raise RuntimeError('incomplete read')
    return dict(commit=ref, tree=tree, path_hash=all_blobs.hexdigest(),
                stats=stats, per_root=volumes, topics={k:len(v) for k,v in hits.items()},
                files_matched=len(counts), multi_topic=counts.most_common(25), paths=hits)


if __name__ == '__main__':
    print(json.dumps(scan(sys.argv[1], *sys.argv[2:]), sort_keys=True))
