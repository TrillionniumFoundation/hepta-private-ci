"""Verify every tracked main-tree byte and retain a bounded topical inventory.

Run against a complete detached checkout. This is content verification plus
search, not a claim that every historical file has had a semantic review.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

PATTERNS = {
    'hcsn': r'hcsn|continuous.spiking',
    'free_boundary': r'he[ _-]xiong|rollover risk|smooth.pasting|free.boundary',
    'continuous_time': r'plan_hcsn_interval|HcsnTime|HcsnSupervisor|HcsnTaskFlowDriver',
    'candidate': r'prepare_hcsn_publication|HEPTTB01|HcsnShadowReadout',
}


def command(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args])


def scan(root, out):
    head = command(root, 'rev-parse', 'HEAD').decode().strip()
    records, matches, suffixes, tops = [], [], Counter(), Counter()
    n_text = n_other = total = 0
    unique = {}
    expressions = {name: re.compile(value, re.I) for name, value in PATTERNS.items()}
    entries = command(root, 'ls-tree', '-rz', 'HEAD').split(b'\0')
    for entry in entries:
        if not entry:
            continue
        meta, raw_path = entry.split(b'\t', 1)
        mode, kind, object_id = meta.decode().split()
        path = raw_path.decode()
        if kind != 'blob':
            raise RuntimeError('unexpected non-blob ' + path)
        file = root / path
        raw = os.readlink(file).encode() if mode == '120000' else file.read_bytes()
        actual = hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest()
        if actual != object_id:
            raise ValueError('worktree content differs from fixed Git object: ' + path)
        sha256 = hashlib.sha256(raw).hexdigest()
        records.append(dict(path=path, git_blob=object_id, sha256=sha256, bytes=len(raw)))
        unique[object_id] = len(raw)
        total += len(raw)
        suffixes[Path(path).suffix or '(none)'] += 1
        tops[path.split('/')[0]] += 1
        text = None
        if b'\0' not in raw:
            try:
                text = raw.decode('utf-8')
            except UnicodeDecodeError:
                pass
        if text is None:
            n_other += 1
            continue
        n_text += 1
        found = {}
        for name, regex in expressions.items():
            lines = [i for i, line in enumerate(text.splitlines(), 1) if regex.search(line)]
            if lines or regex.search(path):
                found[name] = dict(count=len(lines), first_lines=lines[:8])
        if found:
            matches.append(dict(path=path, git_blob=object_id, matches=found))
    packed = json.dumps(records, ensure_ascii=False, separators=(',', ':')).encode()
    out.mkdir(parents=True, exist_ok=True)
    manifest = out / 'current_main_manifest.json.gz'
    manifest.write_bytes(gzip.compress(packed, mtime=0))
    summary = dict(observed_at_utc=datetime.now(timezone.utc).isoformat(), main_commit=head,
                   semantic_review_is_targeted=True, all_history_reread=False,
                   verified_paths=len(records), unique_blobs=len(unique),
                   total_path_bytes=total, unique_blob_bytes=sum(unique.values()),
                   utf8_text_paths=n_text, binary_or_non_utf8_paths=n_other,
                   tracked_git_blob_mismatches=0,
                   manifest_sha256=hashlib.sha256(manifest.read_bytes()).hexdigest(),
                   patterns=PATTERNS, extensions=dict(suffixes.most_common()),
                   top_level_paths=dict(tops.most_common()), topical_matches=matches)
    (out / 'current_main_summary.json').write_text(json.dumps(summary, indent=2, ensure_ascii=False)+'\n')
    print(json.dumps({k: summary[k] for k in ('main_commit', 'verified_paths', 'unique_blobs',
                                             'total_path_bytes', 'utf8_text_paths',
                                             'binary_or_non_utf8_paths', 'tracked_git_blob_mismatches')}))
    return summary


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('checkout', type=Path)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parent)
    args = parser.parse_args()
    scan(args.checkout, args.output)
