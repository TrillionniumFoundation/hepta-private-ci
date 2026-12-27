"""Validate aggregate factorial and paired contrasts. No generated text or token IDs."""
from pathlib import Path
from audit import tables
from exit_cross import HERE,KEEP,REPLY,CELLS,METRICS,EDGES,sha,encode
import json,sys,zlib,argparse


def block(item,n):
    assert item['n']==n and 0<=item['same_prefix']<=n
    assert set(item['totals'])==set(CELLS) and set(item['effects'])==set(METRICS)
    assert set(item['paired'])==set(METRICS)-{'tokens'}
    totals=item['totals']
    for cell in CELLS:
        s=totals[cell]
        assert n<=s['tokens']<=2*n
        assert 0<=s['canonical']<=s['correct']<=s['format']<=s['stop']<=n
        assert s['canonical']<=s['first_digit']<=n
    for tag in METRICS:
        a,b,c,d=[totals[k][tag] for k in CELLS]
        r=item['effects'][tag]
        assert r['twice_history']==c-a+d-b and r['twice_answer']==b-a+d-c
        assert r['interaction']==a-b-c+d
        assert min(r['positive'],r['negative'])>=0
        assert 0<=r['positive']+r['negative']<=n-item['same_prefix']
        assert r['positive']-2*r['negative']<=r['interaction']<=2*r['positive']-r['negative']
        if tag=='tokens':
            continue
        for i,j in EDGES:
            pair=item['paired'][tag][i+'_'+j]
            tables(pair,n,totals[i][tag],totals[j][tag])
            if i[1]==j[1]:
                assert pair['gain']+pair['loss']<=n-item['same_prefix']
    for key,counts in item['natural'].items():
        cell='00' if key.endswith('_base') else '11'
        tables(counts,n,b=totals[cell]['correct'])


def audit(doc,ref):
    assert doc['source']==ref['source']
    expected=['counter.py','analyse.py','exit_cross.py']
    assert doc['scripts']=={f:sha((HERE/f).read_bytes()) for f in expected}
    checks=doc['checks']
    assert checks['calls']==32 and 32<=checks['decode_steps']<=64
    assert checks['restored'] and checks['no_selection'] and 1<=checks['suffix_length']<=8
    assert checks['prefix']==KEEP and checks['reply']==REPLY
    groups=doc['groups']
    assert set(groups)=={'all','copy','lookup','arithmetic','units'}
    total=groups['all']
    assert set(total['natural'])=={'on_base','off_base','on_both','off_both'}
    split=ref['analysis']['on']['pairs']['base_both']['split']
    assert total['same_prefix']==40-sum(x['first64'] for x in split.values())
    block(total,40)
    pieces=[k for k in groups if k!='all']
    for name in pieces:
        block(groups[name],10)
    def check_sums(ensemble,parts):
        if isinstance(ensemble,dict):
            assert all(set(x)==set(ensemble) for x in parts)
            for k,v in ensemble.items():
                check_sums(v,[p[k] for p in parts])
        else:
            assert ensemble==sum(parts)
    check_sums(total,[groups[name] for name in pieces])
    for key,pair in total['natural'].items():
        phase,arm=key.split('_')
        assert pair['both']+pair['loss']==ref['analysis'][phase]['arms']['128'][arm]['correct']
    return dict(digest=sha(encode(doc)),same_prefix=total['same_prefix'],checks=checks,
                correct={k:v['correct'] for k,v in total['totals'].items()})


def main():
    if not __debug__:
        raise RuntimeError('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('--ingest',type=Path)
    p.add_argument('--folder',type=Path,default=HERE)
    ns=p.parse_args()
    ref=json.loads((ns.folder/'counter.json').read_bytes())
    target=ns.folder/'exit.json'
    raw=zlib.decompress(ns.ingest.read_bytes()) if ns.ingest else target.read_bytes()
    doc=json.loads(raw)
    assert encode(doc)==raw and len(raw)<100000
    result=audit(doc,ref)
    if ns.ingest:
        target.write_bytes(raw)
    print(json.dumps(result))


if __name__=='__main__':
    main()
