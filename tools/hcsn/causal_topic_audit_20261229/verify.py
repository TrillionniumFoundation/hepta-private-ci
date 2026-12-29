"""Offline structure checks or full reread with current TSV and body store."""
from expand import *
import re
TREE='284863d9d5b2afa1809f2b65aa89c7e060843c75b35eed23f8f8b3c45e41fd13'


def verify(tree=None,folder=None):
    records=json.loads((P/'objects.json').read_bytes())
    base=json.loads((BASE/'objects.json').read_bytes())
    report=json.loads((P/'overview.json').read_bytes())
    lines=(P/'paths.tsv').read_text()
    keys=set()
    for row in lines.splitlines():
        h,n,p=row.split('\t')
        check(h not in keys and h not in base and 'hcsn' not in p.lower(),'scope')
        check(re.fullmatch(r'[a-f0-9]{40}',h) and int(n)==records[h][0] and
              re.fullmatch(r'[a-f0-9]{64}',records[h][1]),'ledger')
        keys.add(h)
    check(set(records)==keys and len(keys)==2444,'ids')
    check(describe(records)==report['measured'],'summary')
    combined=describe(dict(base,**records))
    check((combined['files'],combined['bytes'])==(4674,168066420),'totals')
    if tree:
        check(hashlib.sha256(tree.read_bytes()).hexdigest()==TREE,'wrong source')
        selected,names,same,counts=select(tree,folder)
        check(selected==lines and all(report[k]==v for k,v in counts.items()),'selection')
        checked=set()
        for p,h,n,tags in names:
            if p in same:
                check(records[h][1]==same[p]['sha256'],'earlier digest')
                checked.add(h)
        check(len(checked)==report['old_sha256_verified'],'prior')
        check(analyze(folder,lines)==records,'new read')
    return dict(combined=combined,reread=bool(tree))


if __name__=='__main__':
    print(json.dumps(verify(*map(Path,sys.argv[1:])),sort_keys=True))
