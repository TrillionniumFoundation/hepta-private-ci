"""Offline extractor. Do not pass the combined raw file to inference."""
from pathlib import Path
import hashlib, re, sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from protocol import PROTOCOL, REPO, PATH, N, h, lock, need, pack, parse, save, show, view

def rows(raw):
    # JSONL splits on ASCII LF. Never split Unicode line separators inside a string.
    parts = raw.split(b'\n')
    if parts and not parts[-1]:
        parts.pop()
    need(len(parts) == N, 'must contain the complete original test split')
    for line in parts:
        item = parse(line.decode('utf8'))
        need(type(item) is dict and 'question' in item and set(item) <= {'question','answer'},
             'unexpected record layout')
        yield item

def extract(raw, revision, digest):
    # A pre-attested Git blob object ID or independently pinned raw-file SHA-256.
    need(re.fullmatch('[0-9a-f]{40}', revision), 'require full source revision')
    oid = hashlib.sha1(b'blob %d\0' % len(raw) + raw).hexdigest()
    sha = h(raw)
    need(digest in (oid, sha), 'source identity mismatch')
    source = dict(repo=REPO, path=PATH, revision=revision, blob=oid, sha256=sha,
                  bytes=len(raw), expected=digest)
    questions = view([item['question'] for item in rows(raw)])
    ticket = dict(protocol=PROTOCOL, n=N, lock=lock(), source=source,
                  questions=h(pack(questions)))
    return ticket, questions

def prepare(raw_path, revision, digest, folder):
    ticket, questions = extract(raw_path.read_bytes(), revision, digest)
    folder.mkdir(exist_ok=False, mode=0o700)
    save(folder/'questions.json', questions)
    save(folder/'INPUT.json', ticket)
    return ticket

if __name__ == '__main__':
    _, data, revision, expected, out = sys.argv
    show(prepare(Path(data), revision, expected, Path(out)))
