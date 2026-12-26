"""Compare two successive sets of newly observed references to the original main snapshot."""
import hashlib
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'v7/audit'))
from snapshot import BASE,tree


def generate():
    base=tree(BASE)
    results=[]
    batch='later.tsv' if '--later' in sys.argv else 'recent.tsv'
    for line in (HERE/batch).read_text().splitlines():
        sha,ref=line.split()
        new=tree(sha)
        changed=sorted(k for k in (base.keys()|new.keys()) if new.get(k)!=base.get(k))
        focus=[k for k in changed if re.search('multimodal|portfolio|merton|hepta-neuron|hcsn|hepta-ndu',k,re.I)]
        digest=hashlib.sha256()
        for k in changed:
            inputs=[k,base.get(k),new.get(k)]
            digest.update(json.dumps(inputs,separators=(',',':')).encode()+b'\n')
        results.append(dict(commit=sha,ref=ref,paths=len(new),changed=len(changed),focus=len(focus),
                    neuron_src=sum(k.startswith('codex-rs/hepta-neuron/src/') for k in changed),
                    ndu_src=sum(k.startswith('codex-rs/hepta-ndu/src/') for k in changed),
                    delta_sha256=digest.hexdigest()))
    print(json.dumps(dict(base=BASE,refs=results),indent=2))


if __name__=='__main__':
    generate()
