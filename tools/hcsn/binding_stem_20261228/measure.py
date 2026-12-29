"""Score the frozen dual panels. Do not include any questions or answer strings."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from .benchmark.score_bind import score
from .circuit import SIZES


def measure(samples, runs, controls):
    manifest = json.loads((samples/'manifest.json').read_bytes())
    original = runs/'original'
    alias = runs/'renamed'
    counts = json.loads((original/'summary.json').read_bytes())
    counts2 = json.loads((alias/'summary.json').read_bytes())
    methods = ['direct']+[s+'_'+k for s in SIZES for k in ('main','compact_equal','reset','slow')]
    panels,methods_report = {},{}
    def read(p):
        return [x.strip().casefold() for x in json.loads(p.read_bytes())]
    comp = read(controls/'full_original.json')+read(controls/'full_renamed.json')
    target = read(samples/'gold.json')+read(samples/'renamed_gold.json')
    base = read(original/'direct.json')+read(alias/'direct.json')
    for method in methods:
        a,b = original/(method+'.json'),alias/(method+'.json')
        report = score(samples,a,b)
        decisions = read(a)+read(b)
        if len(decisions)!=8000:
            raise ValueError('missing outputs')
        key = sha256(json.dumps(decisions,separators=(',',':')).encode()).hexdigest()
        panels.setdefault(key,report['metrics'])
        differences = {}
        for name,other in [('direct',base),('symbolic',comp)]:
            triples = list(zip(decisions,other,target,strict=True))
            differences[name] = dict(unequal=sum(x!=y for x,y,z in triples),
                                     wins=sum(x==z and y!=z for x,y,z in triples),
                                     losses=sum(x!=z and y==z for x,y,z in triples))
        if any(v!=counts2[method].get(k) for k,v in counts[method].items() if k!='seconds'):
            raise ArithmeticError('rename changed operation counts')
        methods_report[method] = dict(profile=key,vs=differences,
                                      original=counts[method],alias_seconds=counts2[method]['seconds'])
    return dict(freeze='347a31afd8988718a57dd19cbc88ea2a0fe7a805',
                corpus=manifest, methods=methods_report, profiles=panels)


if __name__=='__main__':
    print(json.dumps(measure(*map(Path,sys.argv[1:])),indent=2,allow_nan=False))
