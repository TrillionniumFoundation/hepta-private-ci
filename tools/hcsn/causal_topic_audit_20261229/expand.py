"""Join a current path census with the previous fixed public topic manifest."""
from pathlib import Path
import gzip,hashlib,json,sys
from collections import Counter
P=Path(__file__).resolve().parent
BASE=P.parent/'causal_body_audit_20261229'
sys.path.insert(0,str(BASE))
from inventory import analyze,check,describe

SUFFIX=set('.md .csv .json .txt .py .hepta .rs .jsonl .toml .tsv .mdx .cc .cu .c .tex .yaml .yml .rst .sh .log .js .ts .hh .cpp .lock .go .hpp'.split())


def select(tree,folder):
    rows=[r.split('\t') for r in tree.read_text().splitlines()]
    tree_map={p:(h,int(n)) for h,n,p in rows}
    check(len(tree_map)==len(rows)==23725,'tree')
    manifest='research/hcsn_rollover_theta_20261229/coverage/CURRENT_TEXT_MANIFEST.json.gz'
    sha,n=tree_map[manifest]
    b=(folder/sha).read_bytes()
    check(len(b)==n and hashlib.sha1(b'blob '+str(n).encode()+bytes(1)+b).hexdigest()==sha,'manifest')
    old=json.loads(gzip.decompress(b))
    index={r['path']:r for r in old}
    pinned=json.loads((BASE/'objects.json').read_bytes())
    check(len(index)==len(old)==19777,'old scope')
    same={p:v for p,v in index.items() if p in tree_map and tree_map[p]==(v['git_blob'],v['bytes'])}
    extra={}
    names=[]
    for p,(h,n) in tree_map.items():
        if h in pinned or 'hcsn' in p.lower():continue
        if p in same:
            tags=same[p]['topics']
            if not tags:continue
            level=1 if any(y in tags for y in ('hcsn','parameter_field','cell_system')) else 3
        else:
            if Path(p).suffix.lower() not in SUFFIX or n>=5000000:continue
            level=2
            tags=[]
        extra[h]=min(extra.get(h,(level,n,h,p)),(level,n,h,p))
        names.append([p,h,n,tags])
    chosen=sorted(extra.values())
    lines=''.join(f'{h}\t{n}\t{p}\n' for level,n,h,p in chosen)
    return lines,names,same,dict(tree_paths=len(tree_map),old_paths=len(index),same=len(same),
              carried_topics=sum(bool(r['topics']) for r in same.values()),
              previous_topics=dict(Counter(y for p,h,n,t in names for y in t)),
              distinct_level_counts=dict(Counter(str(i) for i,n,h,p in chosen)),paths=len(names),
              files=len(chosen),bytes=sum(n for i,n,h,p in chosen))


def make(tree,folder):
    lines,names,same,counts=select(tree,folder)
    records=analyze(folder,lines)
    independently_compared=set()
    for p,h,n,t in names:
        if p not in same:continue
        check(same[p]['sha256']==records[h][1],p)
        independently_compared.add(h)
    counts['old_sha256_verified']=len(independently_compared)
    counts['measured']=describe(records)
    counts['outside_named_scope']=True
    counts['bucket_counts_overlap']=True
    (P/'paths.tsv').write_text(lines)
    (P/'objects.json').write_text(json.dumps(records,sort_keys=True,separators=(',',':'))+'\n')
    return counts


if __name__=='__main__':
    print(json.dumps(make(Path(sys.argv[1]),Path(sys.argv[2])),indent=2,sort_keys=True))
