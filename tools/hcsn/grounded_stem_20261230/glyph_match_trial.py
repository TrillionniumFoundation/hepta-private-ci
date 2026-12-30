"""Re-export selected values from sealed proposals; no tickets or reference labels."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from glyph_match import compare,check_candidate,require
from glyph_match_export import render,candidate
from glyph_match_probe import probes,row
from visible_calc import BASE,visible_rows


def exact(case,check):
    if case=='synthetic':
        source=BASE/'booking_desk_proposals.jsonl'
        pin='d93ad614f8d52166c87463a8c78214a2288666a2b9114a81b8bf0f011affb5ed'
        ids=[0,1,2,3]
    else:
        source=check/'booking_next_memory.jsonl'
        pin='2e318495df8e0f14f7d70d3421f08442ce70545bd9bdb1d8fd1fdde55ae1b996'
        ids=[15,42,59,70,72,98,99,119,134,136]
    original=source.read_bytes()
    require(sha256(original).hexdigest()==pin,'input identity')
    records=[]
    for i in ids:
        x=json.loads(original.splitlines()[i])
        records.append(dict(tx='D%03d'%i,venue=x['name'],domain=x['intent'],people=x['people'],
                            time=x['time'],date=x['date'],rooms=x['rooms'],nights=x['nights']))
    with render(visible_rows(case,check)) as observed:
        outcome=check_candidate(observed,records)
    require(outcome['pixel_equal'] and not observed.exists(),'positive replay')
    return outcome


def catalog():
    # The closed-set example intentionally includes one different name and four plausible
    # encodings with different code points. Only the pixel counts feed the shortlist.
    values=['Astra Vale','\u0410stra Vale','Astra Val\u0435','\u0410stra Val\u0435','Astro Vale']
    variants=[]
    with candidate([row(0,values[0])]) as observed:
        for name in values:
            outcome=check_candidate(observed,[row(0,name)])
            variants.append(dict(codepoints=['U+%04X'%ord(c) for c in name],result=outcome))
    require(not observed.exists(),'cleanup')
    hits=[i for i,v in enumerate(variants) if v['result']['pixel_equal']]
    def verdict(pool):
        matched=[i for i in pool if i in hits]
        return dict(pool=pool,matched=matched,status='none' if not matched else
                    'ambiguous' if len(matched)>1 else 'unique_in_list')
    return dict(trials=variants,shortlists=[verdict(p) for p in ([0,4],[4],[0,1,2,3,4],[1,4])])


def collision_page():
    # Post-hoc isolation of the zero-difference rows, excluding the two distinguishable pairs.
    _,names,a,b=next(t for t in probes() if t[0]=='lookalike')
    ix=[0,1,2,3,5,6,7,9]
    left=[a[i] for i in ix]
    right=[b[i] for i in ix]
    require(all(d['venue']!=e['venue'] for d,e in zip(left,right,strict=True)),'identity')
    with candidate(left) as observed:
        out=check_candidate(observed,right)
    require(not observed.exists(),'cleanup')
    return dict(posthoc=True,selected=[names[i] for i in ix],comparison=out)


def main(folder):
    report=dict(version='glyph.match.1',modal_input='gray pixels',release=False)
    for case in ('synthetic','next'):
        report[case]=exact(case,folder)
        print(case,'OK',file=sys.stderr,flush=True)
    report['collision']=collision_page()
    print('collision page',report['collision']['comparison']['pixel_equal'],file=sys.stderr,flush=True)
    report['catalog']=catalog()
    print('catalog',report['catalog']['shortlists'],file=sys.stderr,flush=True)
    print(json.dumps(report,separators=(',',':'),sort_keys=True))


if __name__=='__main__':
    main(Path(sys.argv[1]))
