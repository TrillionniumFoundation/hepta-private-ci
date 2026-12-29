"""Check public aggregates and optional supplementary digest indexes with Python 3.10+."""
import argparse
from collections import Counter, defaultdict
import csv
import gzip
import hashlib
import json
from pathlib import Path
import re

HERE=Path(__file__).resolve().parent


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sum_by(values):
    out=Counter()
    for v in values.values():
        out.update(v)
    return out


def tsv(path, identity, compressed=False):
    data=path.read_bytes()
    require(digest(data)==identity, 'index digest')
    decoded=gzip.decompress(data) if compressed else data
    return list(csv.DictReader(decoded.decode('utf-8').splitlines(),delimiter='\t'))


def check():
    parser=argparse.ArgumentParser()
    parser.add_argument('--supplement', type=Path, help='Directory with the five audit indexes')
    parser.add_argument('--candidates', type=Path, help='Optional original distinct_text_candidates.tsv')
    parser.add_argument('--blobs', type=Path, help='Optional original byte files named by Git blob identifier')
    args=parser.parse_args()
    stats=json.loads((HERE/'coverage.json').read_bytes())
    syntax=json.loads((HERE/'syntax_summary.json').read_bytes())
    sources=json.loads((HERE/'findings_sources.json').read_bytes())['records']
    totals=stats['totals']
    for field in ('objects','bytes','paths','verified_objects','verified_paths','verified_bytes'):
        require(sum_by(stats['by_language'])[field]==totals[field],field)
        require(sum_by(stats['by_file_size'])[field]==totals[field],field)
    require(sum(stats['final_status'].values())==totals['objects'],'status counts')
    require(stats['final_status']['ok']==totals['verified_objects'],'verified count')
    require(sum(syntax['partition'].values())==syntax['status']['parsed'],'syntax partition')
    require(sum(syntax['status'].values())==syntax['checked']==stats['by_language']['Python']['verified_objects'],'Python coverage')
    require(len(sources)==len({r['blob'] for r in sources}),'source duplication')
    require(all(re.fullmatch('[0-9a-f]{40}',v['revision']) for v in sources),'invalid revision')
    if args.supplement is None:
        require(args.blobs is None and args.candidates is None,'additional files require --supplement')
        print('PASS: aggregate checks only')
        return
    folder=args.supplement
    files={k:tsv(folder/k,v,k.endswith('.gz')) for k,v in stats['index_sha256'].items()}
    refs=tsv(args.candidates,stats['source_sha256']) if args.candidates else []
    source=files['verified_index.tsv.gz']
    syntax_rows=tsv(folder/'syntax_index.tsv.gz',syntax['index_sha256'],True)
    require(not refs or len(refs)==totals['paths'],'path count')
    require(len(source)==len({r['git_blob'] for r in source})==totals['objects'],'object count')
    rows=defaultdict(list)
    for i,r in enumerate(refs,1):
        rows[r['blob']].append(i)
    if not refs:
        for r in source:
            rows[r['git_blob']]=list(map(int,r['source_rows_1based'].split(',')))
    require(sorted(i for ids in rows.values() for i in ids)==list(range(1,totals['paths']+1)),'row coverage')
    candidates={(r['blob'],r['representative_head'],r['path']) for r in refs}
    per_lang=defaultdict(Counter)
    status=Counter()
    hit_topics=defaultdict(Counter)
    checked={}
    writing=Counter()
    if args.blobs:
        import scan_rules
        syntax_lookup={r['blob']:r for r in syntax_rows}
    for r in source:
        sha=r['git_blob']
        require(re.fullmatch('[a-f0-9]{40}',sha),'bad content ID')
        require(rows[sha]==list(map(int,r['source_rows_1based'].split(','))),'alias mapping')
        require(not refs or all(refs[i-1]['size']==r['bytes'] for i in rows[sha]),'source length')
        state=r['final']
        status[state]+=1
        n=int(r['bytes'])
        lang=per_lang[r['language']]
        lang.update(objects=1,bytes=n,paths=len(rows[sha]))
        if state!='ok':
            continue
        checked[sha]=r
        lang.update(verified_objects=1,verified_bytes=n,verified_paths=len(rows[sha]))
        require(re.fullmatch('[a-f0-9]{64}',r['sha256']),'bad content digest')
        if args.blobs:
            raw=(args.blobs/sha).read_bytes()
            require(len(raw)==n and digest(raw)==r['sha256'],'actual bytes')
            require(hashlib.sha1(f'blob {n}\0'.encode()+raw).hexdigest()==sha,'actual Git identity')
            expected=scan_rules.profile(raw.decode('utf-8'),r['language'])
            require(expected==(r['topics'],r['writing_system'],int(r['negative_numeric_lines'])),'content classification')
            if r['language']=='Python':
                try:
                    bits=scan_rules.flags(raw)
                    state='parsed'
                except (SyntaxError,ValueError,UnicodeDecodeError,RecursionError) as exc:
                    bits=''
                    state=type(exc).__name__
                require(syntax_lookup[sha]['state']==state and syntax_lookup[sha]['flags']==bits,'syntax classification')
        writing[r['writing_system']]+=1
        for topic,flag in zip(stats['topic_order'],r['topics'],strict=True):
            require(flag in ('0','1'),'topic flag')
            if flag=='1':
                hit_topics[topic]['verified_texts']+=1
                if r['language']=='Markdown':
                    hit_topics[topic]['markdown']+=1
    require(dict(per_lang)==stats['by_language'],'language counts')
    require(dict(status)==stats['final_status'],'final status totals')
    require(dict(hit_topics)==stats['topics'],'topic totals')
    require(dict(writing)==stats['writing_systems'],'script totals')
    require({r['git_blob'] for r in files['remaining.tsv']}==set(rows)-set(checked),'remaining')
    require(Counter(r['attempt_status'] for r in files['attempt_failures.tsv'])==stats['attempt_failures'],'error history')
    require({r['blob'] for r in syntax_rows}=={x for x,r in checked.items() if r['language']=='Python'},'syntax roster')
    require(Counter(x['state'] for x in syntax_rows)==syntax['status'],'syntax status')
    syntax_hits=Counter()
    for row in syntax_rows:
        if row['state']=='parsed':
            syntax_hits.update(k for k,v in zip(syntax['labels'],row['flags'],strict=True) if v=='1')
    require(syntax_hits==syntax['contains'],'syntax hit totals')
    for r in sources:
        require(not refs or (r['blob'],r['revision'],r['path']) in candidates,'evidence membership')
        require(checked[r['blob']]['sha256']==r['sha256'],'evidence identity')
    print('PASS: aggregates and indexes'+(' + candidate inventory' if refs else '')+(' + original file bytes' if args.blobs else ''))


if __name__=='__main__':
    check()
