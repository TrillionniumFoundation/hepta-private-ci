"""Reproduce the path census and the narrower source scan from a Git checkout."""
import argparse
import ast
from collections import Counter
from hashlib import sha1, sha256
import json
from pathlib import Path
import re
import subprocess

REV = 'b5b4cf1fe2305c1c620dc2a8c77754936e439fae'
EXT = {'.rs','.py','.md','.hepta','.hiaasm','.hia','.toml','.cc','.cpp','.h','.ts','.cu'}
PATTERNS = dict(renewal=r'renewal|ready_state|ready0|更新过程', theta=r'theta|θ',
    field=r'parameter.field|PFT|参数场', edit=r'edit|编辑|赋权', hia=r'\bhia\b|hia[_-]',
    memory=r'memory|记忆', split=r'split|分裂', transfer=r'holdout|held.out|留出|迁移',
    spike=r'spik|脉冲', qvi=r'\bqvi\b|quasi.variational', multimodal=r'multimodal|多模态')


def git_rows():
    rows = subprocess.check_output(['git','ls-tree','-rzl',REV]).split(b'\0')
    for row in rows:
        if row:
            meta,path=row.split(b'\t',1)
            _,_,sha,n=meta.split()
            yield path.decode(),sha.decode(),None if n==b'-' else int(n)


def scan(rows,cache=None):
    entries = sorted(rows)
    h = [r for r in entries if 'hcsn' in r[0].lower()]
    sources = [r for r in h if Path(r[0]).suffix.lower() in EXT]
    unique = {}
    for path,sha,n in sources:
        unique.setdefault(sha,(path,n))
    parsed, failures, classes, functions = 0,[],0,0
    terms = Counter()
    lines, byte_count = 0,0
    for sha,(path,n) in sorted(unique.items()):
        data = ((cache/sha).read_bytes() if cache else
                subprocess.check_output(['git','cat-file','blob',sha]))
        if len(data)!=n or sha1(b'blob %d\0'%n+data).hexdigest()!=sha:
            raise ValueError('missing or changed object: '+path)
        text=data.decode('utf-8-sig')
        byte_count+=len(data)
        lines+=len(text.splitlines())
        for term,pattern in PATTERNS.items():
            if re.search(pattern,text,re.I):
                terms[term]+=1
        if path.endswith('.py'):
            try:
                tree=ast.parse(text)
            except SyntaxError as ex:
                failures.append([path,ex.lineno])
                continue
            parsed+=1
            classes+=sum(isinstance(x,ast.ClassDef) for x in ast.walk(tree))
            functions+=sum(isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef)) for x in ast.walk(tree))
    return dict(commit=REV, all_paths=len(entries), all_unique=len({r[1] for r in entries}),
        hcsn_paths=len(h), hcsn_unique=len({r[1] for r in h}), hcsn_path_bytes=sum(r[2] for r in h),
        suffixes=sorted(EXT), scanned_paths=len(sources), scanned_blobs=len(unique),
        verified_utf8_bytes=byte_count, text_lines=lines, scanned_sha_list_sha256=
        sha256(('\n'.join(sorted(unique))+'\n').encode()).hexdigest(),
        lexical_blob_hits=terms, python_ast=dict(parsed=parsed,failures=failures,
            classes=classes,functions=functions),scope='Mechanical census only. No semantic proof.')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--tree',type=Path)
    p.add_argument('--cache',type=Path)
    a=p.parse_args()
    rows=json.loads(a.tree.read_text()) if a.tree else git_rows()
    print(json.dumps(scan(rows,a.cache),indent=2,sort_keys=True))
