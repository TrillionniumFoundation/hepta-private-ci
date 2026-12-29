"""Include the entire 128-item first panel, even its 13 short references."""
from registry import *
from screen import Pattern,closest


def refs():
    known=prior_records()
    check(len(known)==596,'prior eligible')
    first={repo+'/'+name:masked(rows) for repo in ARMS
           for name,rows in load(CROSS/'data'/(repo+'.json')).items()}
    check(len(first)==128 and all(first.values()),'prior cross')
    older={k:v for k,v in load(PREVIOUS/'earlier.json').items() if 0<len(v)<8}
    older.update({'known/'+k:masked(r) for k,r,x in support() if r and len(r)<8})
    older.update({'final/'+k:masked(r) for k,r in load(PREVIOUS/'data/events.json').items() if r and len(r)<8})
    check(len(older)==16,'tiny')
    first_small={k:v for k,v in first.items() if len(v)<8}
    known.update({k:v for k,v in first.items() if len(v)>=8})
    check(len(first_small)==13 and len(known)==711,'references')
    return {k:Pattern(v) for k,v in known.items()},first_small,older


def direct(query,panel):
    value,name=max((similarity(query.keys,bytes(v)),k)
                   for k,v in panel.items())
    return dict(score=value,closest=name,total=len(panel))


def run(path,out):
    verify()
    known,first_small,tiny=refs()
    raw=[load(path/(repo+'.json')) for repo in ARMS]
    groups=[{k:Pattern(masked(r)) for k,r in panel.items() if r and len(r)>=8} for panel in raw]
    result={}
    for i,repo in enumerate(ARMS):
        hist=known.copy()
        panel={}
        for k,r in raw[i].items():
            if k not in groups[i]:
                panel[k]=dict(status='unsupported' if r is None else 'short',n=0 if not r else len(r))
                continue
            x=groups[i][k]
            prior=closest(x,hist)
            opposite=closest(x,groups[1-i])
            short=direct(x,first_small)
            older=direct(x,tiny)
            standard=max(prior['score'],opposite['score'])
            score=max(standard,short['score'])
            panel[k]=dict(status='kept' if score<.8 else 'near',n=len(r),score=score,standard=standard,
                          tiny_score=max(score,older['score']),prior=prior,opposite=opposite,
                          first_short=short,older_short=older)
            hist[repo+'/'+k]=x
        result[repo]=panel
        print(repo,Counter(x['status'] for x in panel.values()),flush=True)
    save(out,result)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('out',type=Path)
    arg.add_argument('--data',type=Path,default=HOME/'data')
    opts=arg.parse_args()
    run(opts.data,opts.out)
