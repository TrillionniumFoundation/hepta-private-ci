"""Download an immutable MSR-VTT sample for local research, without redistributing media."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys

REV = '947b139d0c591235a3f311e45a31a88461bad0d2'
URL = 'https://huggingface.co/datasets/VLM2Vec/MSR-VTT/resolve/' + REV
SIZES = {'train': 192, 'validate': 96, 'test': 96}


def order(key):
    return hashlib.sha256(('hepta-movie-13/' + key).encode()).hexdigest()


def assignment(rows):
    seen = set()
    out = []
    for part, n in SIZES.items():
        pool = sorted((r for r in rows if ('train' if r['id'] < 6513 else 'validate' if r['id'] < 7010 else 'test') == part), key=lambda r: order(r['video_id']))
        count = 0
        for r in pool:
            if r['url'] in seen:
                continue
            seen.add(r['url'])
            out.append((part, r['video_id']))
            count += 1
            if count == n:
                break
        assert count == n, (part, count)
    return out


def fetch(root):
    root.mkdir(exist_ok=True, parents=True)

    def get(src, name):
        path = root / name
        if not path.exists():
            tmp = path.with_suffix('.part')
            subprocess.run(['curl', '-fsSL', '--retry', '3', '--max-time', '100',
                            URL + '/' + src, '-o', str(tmp)], check=True)
            tmp.replace(path)
        return hashlib.sha256(path.read_bytes()).hexdigest()

    sha = get('raw_data/MSRVTT_data.json', 'annotations.json')
    rows = assignment(json.loads((root / 'annotations.json').read_text())['videos'])

    def run(pair):
        part, vid = pair
        name = vid + '.mp4'
        return [part, vid, get('raw_videos/' + name, name)]

    with ThreadPoolExecutor(6) as pool, (root / 'manifest.jsonl').open('w') as f:
        print(json.dumps(['annotations', REV, sha]), file=f)
        for row in pool.map(run, rows):
            print(json.dumps(row), file=f, flush=True)


if __name__ == '__main__':
    fetch(Path(sys.argv[1]))
