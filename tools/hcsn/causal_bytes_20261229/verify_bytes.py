"""Offline, no book required. Verify scores, released matrices and prefix causality."""
import json
import numpy as np
from byte_model import HERE,SIZES,load,check,digest,events,sha
from score_bytes import summarize


def verify(size):
    m,f,w=load(size)
    root=HERE/'results'/size
    r=json.loads((root/'build.json').read_bytes())
    check(m.d==r['state_count']==r['prefix']+r['suffix']+256,'state count')
    check(r['scaled_sigma_min_lower']>0 and r['max_abs_logit_error']<2e-5,'linear inversion')
    check(r['hia']['pairs']==(m.d+1)*m.d*m.layers,'compiler')
    check(w.size==r['matrix_count'] and digest(m.head)==r['identity']['original_head'],'head')
    s="I don't think that “Yet” is a name. He’d see it.".encode()
    a=f.encode(s)
    for j in range(1,len(s)):
        check(np.array_equal(f.encode(s[:j]),a[:j]),'prefix')
    z=m.run(events(np.r_[-1,np.unique(a),m.d-1][:,None]))[0][:,0]@w.T
    goal=np.vstack([f.bias,f.y[np.unique(a)],f.y[-1]])
    check(np.max(abs(z-goal))<.0001,'runtime logits')
    man=json.loads((HERE/'manifest.json').read_bytes())
    report={}
    for split in ('validation','test','dense_validation'):
        score=json.loads((root/(split+'.json')).read_bytes())
        windows=score['windows']
        ref=split.replace('dense_','')
        dense=split!=ref
        check(score['split']==ref and score['size']==size and score['dense']==dense and
              score['weights']==digest(w) and score['manifest']==sha(HERE/'manifest.json'),'identity')
        expected=[(ch['chapter'],j,min(64,ch['bytes']-1-j)) for ch in man['chapters']
                  if ch['chapter'] in man['splits'][ref] for j in range(0,ch['bytes']-1,64)]
        expected=sorted(expected,key=lambda row:row[2]!=64)
        if dense: expected=expected[:16]
        check(expected==[(r['ch'],r['offset'],r['n']) for r in windows],'exact coverage')
        check(score['hia']['pairs']==sum(n for _,_,n in expected)*m.d*m.layers,'state count')
        stats=summarize(windows)
        for tag,arm in stats.items():
            for k,v in arm.items():
                check(abs(score['summary'][tag][k]-v)<1e-10,'metric')
        diff=lambda x:x['continuous']['nll']-x['rule_only']['nll']
        chapters={ch:diff(summarize([r for r in windows if r['ch']==ch]))
                  for ch in set(k[0] for k in expected)}
        report[split]=dict(nll={k:v['nll'] for k,v in stats.items()},
                continuous_minus_rule=diff(stats),by_chapter=chapters,
                n=stats['continuous']['n'],hits=stats['continuous']['hits'])
        if ref=='test':
            report['passes']=bool(len(chapters)==2 and diff(stats)<0 and max(chapters.values())<0)
        if split=='validation':
            spectral=summarize(windows[:16])
        if dense:
            report['first_1024_nll_difference']=stats['continuous']['nll']-spectral['continuous']['nll']
            report['first_1024_difference_in_hits']=stats['continuous']['hits']-spectral['continuous']['hits']
    raw=json.loads((root/'decode.json').read_bytes())
    streams=raw['streams']
    check(len(streams)==8 and raw['weight']==digest(w) and raw['size']==size,'decode')
    for row in streams:
        seq=bytes.fromhex(row['raw_hex'])
        check(len(seq)==raw['steps']==64 and seq.decode(errors='replace')==row['continuation'],'generation')
        try: seq.decode(); valid=True
        except UnicodeError: valid=False
        check(valid==row['valid_utf8'],'utf8')
    report.update(valid=sum(r['valid_utf8'] for r in streams),
                  greedy_period4=sum(r['mode']=='greedy' and len(set(bytes.fromhex(r['raw_hex'])[i:i+4]
                    for i in range(0,64,4)))==1 for r in streams))
    return report


if __name__=='__main__':
    for row in (HERE/'LOCK.sha256').read_text().splitlines():
        h,name=row.split()
        check(sha(HERE/name)==h,name)
    print(json.dumps({size:verify(size) for size in SIZES},indent=2))
