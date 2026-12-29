"""Count leading cargo and rustc warning lines, excluding crate totals and notes."""
import argparse
from collections import Counter
from pathlib import Path
import json
import re
import hashlib

def classify(detail):
    if re.search(r'\bgenerated \d+ warnings?\b',detail): return 'crate_summary'
    if detail.startswith('use of deprecated '): return 'deprecated'
    if detail.startswith('hiding a lifetime '): return 'lifetime_syntax'
    if re.search(r'\b(is|are) never (used|read|constructed)\b',detail): return 'dead_code'
    if detail.startswith('patch ') and 'was not used in the crate graph' in detail: return 'unused_patch'
    if detail.startswith('unexpected ') and 'condition' in detail: return 'unexpected_cfgs'
    return 'unclassified'

def observe(path):
    raw=path.read_bytes()
    lines=raw.decode().splitlines()
    categories=Counter()
    for i,line in enumerate(lines):
        if not line.startswith('warning: '):continue
        category=classify(line[9:])
        categories[category]+=1
        if category=='unclassified':
            raise ValueError('unclassified diagnostic')
    names=('b04_probe.rs','b04_ordinary.rs')
    primary=0
    normalized=[]
    for i,line in enumerate(lines):
        if not line.startswith('warning: ') or classify(line[9:])=='crate_summary': continue
        normalized.append(re.sub(r'/home/[^/\s]+/', '<HOME>/', line))
        for location in lines[i+1:i+4]:
            if location.strip().startswith('-->'):
                if any(('/'+name+':') in location for name in names): primary+=1
                break
    summaries=categories.pop('crate_summary',0)
    return dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),crate_summaries=summaries,
                diagnostics=sum(categories.values()),categories=dict(categories),
                changed_file_primary=primary,heading_set_sha256=hashlib.sha256('\n'.join(sorted(normalized)).encode()).hexdigest(),
                errors=sum(bool(re.match(r'^error(?:\[E[0-9]+\])?:',s)) for s in lines))

def audit(root):
    logs={}
    for stage in ('108','115'):
        logs[stage]={kind:observe(root/('step'+stage)/'build'/(kind+'.log')) for kind in ('bins','fixture')}
    logs['caller']=observe(root/'step79dispatch/native115stock/caller.log')
    for kind in ('bins','fixture'):
        def headings(stage):
            file=root/('step'+stage)/'build'/(kind+'.log')
            return Counter(row for row in file.read_text().splitlines()
                           if row.startswith('warning: ') and classify(row[9:])!='crate_summary')
        prior=headings('108')
        actual=headings('115')
        if (sum((actual-prior).values()),sum((prior-actual).values()))!=(1,1):
            raise ValueError('diagnostic heading counts')
        [a]=actual-prior
        [b]=prior-actual
        if classify(a[9:])!='unused_patch' or a.replace('/step115/','/step108/')!=b:
            raise ValueError('one path-dependent patch warning')
    logs['difference_per_build']={'warning_headings':1,'kind':'unused_patch','only_step_directory_changed':True}
    return logs

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    print(json.dumps(audit(parser.parse_args().root),sort_keys=True,indent=2))
