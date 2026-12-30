"""Instrumented pointer calibration and fresh task outcomes, without browser labels."""
import json
import sys
from lab import validate_files,sync_playwright,new_browser,new_page,episode,ThetaMemory,ROOT
from motor import device,command,writes,PROBES,fit_select,np

SUITE = ['click-link','click-checkboxes','click-button-sequence','click-tab-2','enter-text','click-color']


def probe(page, plant, touch):
    page.goto('about:blank')
    page.set_content('<canvas width="400" height="360"></canvas>'
                     '<script>window.samples=[];document.onpointerdown=e=>samples.push('
                     '[Math.round(e.clientX),Math.round(e.clientY)])</script>')
    for xy in PROBES[:4]:
        x,y = plant(xy[None])[0].tolist()
        if touch:
            page.touchscreen.tap(x,y)
        else:
            page.mouse.click(x,y)
    actual=page.evaluate('samples')
    if len(actual)!=4:
        raise ValueError('missing pointer receipt')
    return np.c_[PROBES[:4],actual]


def main(prefix,touch):
    validate_files()
    priors,errors,choice=fit_select()
    kernel=ThetaMemory(backend='hia')
    with sync_playwright() as p,open(prefix+'.jsonl','x') as f:
        b=new_browser(p)
        page=new_page(b,touch)
        hardware=device('coupled',91204)
        samples=probe(page,hardware,touch)
        variants=writes(samples,priors[choice],91204)
        del variants['translation']
        variants['clean']=variants['identity']
        with open(prefix+'_fields.json','x') as dest:
            json.dump(dict(touch=touch,calibration=samples.tolist(),choice=choice,
                           fields={k:w.tolist() for k,w in variants.items()}),dest,indent=2)
        for task in SUITE:
            counts=dict.fromkeys(variants,0)
            for seed in range(42000,42010):
                for k,w in variants.items():
                    def transform(point):
                        cmd=command(np.array([point]),w)
                        return (cmd if k=='clean' else hardware(cmd))[0].tolist()
                    r=episode(page,task,seed,'full',touch,kernel,motor=transform)
                    r['condition']=k
                    counts[k]+=r['ok']
                    print(json.dumps(r,separators=(',',':')),file=f,flush=True)
            print(task,counts,flush=True)
        b.close()


if __name__=='__main__':
    if sys.argv[2] not in ('mouse','touch'):
        raise ValueError('mouse or touch')
    main(sys.argv[1],sys.argv[2]=='touch')
