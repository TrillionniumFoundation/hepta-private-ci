"""Local custodian step. No example-level output. Never publish the two private caches."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

import numpy as np


def read(path,digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest()!=digest:
        raise ValueError('unexpected source')
    return json.loads(raw)


def extract(prepared,archive,destination):
    if sha256(archive.read_bytes()).hexdigest()!='2c60652bc8702579929a92fe8bb10300772c1af303debdc96756ed0cfbe603bb':
        raise ValueError('lexicon digest')
    with np.load(archive,allow_pickle=False) as z:
        vocab = z['vocab'].tolist()
    index = {tuple(k.split()):j for j,k in enumerate(vocab)}
    n = max(map(len,index))
    phrases = []
    for request in read(prepared/'requests.json',
                        'af682e3856dc182f8b9c4858536ae30bfd0824f7ada7fe082a5ff9f00d74de5b'):
        words = tuple(re.findall('[a-z0-9]+',request.casefold()))
        matches = {(index[words[i:k]],3*i//len(words))
                   for i in range(len(words)) for k in range(i+1,min(i+n,len(words))+1)
                   if words[i:k] in index}
        phrases.append(tuple(sorted(matches)))
    patterns = sorted(set(phrases))
    if (len(phrases),len(patterns))!=(5500,1598):
        raise ValueError('pattern mismatch')
    # No request order, original strings, labels or frequencies in inference cache.
    destination.mkdir(mode=0o700)
    (destination/'patterns.json').write_text(json.dumps(patterns,separators=(',',':')))
    labels = read(prepared/'gold.json',
                  '08d08bc7b0ac1d206bbf9914ea34c24d3a586a0713b06f535ebd108e4b8d51c1')
    counts = defaultdict(lambda:[0]*5)
    for sig,y in zip(phrases,labels,strict=True):
        counts[sig][y] += 1
    (destination/'counts.json').write_text(json.dumps([counts[sig] for sig in patterns],separators=(',',':')))
    print('Private pattern and group-count caches prepared.')


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('prepared','lexicon','destination'):
        parser.add_argument(key,type=Path)
    args = parser.parse_args()
    extract(args.prepared,args.lexicon,args.destination)
