"""Local benchmark harness. No real browser profile or external site access."""
from hashlib import sha256
from pathlib import Path
from io import BytesIO
import argparse
import json
import os

import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
from policy import ROOT, ThetaMemory, Policy, MODES

PAGES = Path(os.environ.get('MW_HTML', 'mw')).resolve()
TASKS = (ROOT/'TASKS').read_text().split()
TRANSFER = {'click-test-transfer','click-tab-2-hard','click-checkboxes-transfer','click-checkboxes-large'}
MEMORY = ['click-button-sequence','click-tab-2','click-tab-2-hard']
VIEW = {'width':400,'height':360}

# Visibility via hit tests at multiple positions accommodates overlapping controls.
# Display text, semantic type, state and coordinates only. IDs and scripts stay out.
OBSERVE = """() => {
 const q = document.querySelector('#query').innerText.replace(/\\s+/g,' ').trim();
 const nodes = [];
 const region = document.querySelector('#area');
 const ps = [...region.querySelectorAll('p')].filter(e=>e.getClientRects().length).map(e=>e.innerText);
 for(const e of region.querySelectorAll('button,input,textarea,a,h3,span')) {
   let k=e.tagName.toLowerCase();
   if(k==='input') k=e.type;
   if(k==='a') k=e.parentElement.getAttribute('role')==='tab'?'tab':'link';
   if(k==='h3') k='section';
   if(k==='span') {
     if(getComputedStyle(e).cursor!=='pointer'||!e.innerText.trim()) continue;
     k='link';
   }
   let text=((e.labels&&e.labels.length)?e.labels[0].innerText:e.innerText).trim();
   const active = e.getAttribute('aria-expanded')==='true'||
     (k==='tab' && e.parentElement.getAttribute('aria-selected')==='true');
   if(e.disabled||getComputedStyle(e).visibility!=='visible') continue;
   let pt=null;
   for(const b of e.getClientRects()){
     for(const [u,v] of [[.5,.5],[.22,.22],[.78,.78],[.22,.78],[.78,.22],[.08,.08],[.92,.92],[.08,.92],[.92,.08]]){
       let x=Math.floor(b.x+b.width*u), y=Math.floor(b.y+b.height*v);
       if(x>=0&&x<165&&y>=50&&y<innerHeight&&e.contains(document.elementFromPoint(x,y))){
         pt=[x,y];break;
       }
     }
     if(pt) break;
   }
   if(pt) nodes.push({kind:k,xy:pt,text,active,checked:!!e.checked,
              value:(k==='text'||k==='textarea')?e.value:''});
 }
 return {q,nodes,p:ps};
}"""


def validate_files():
    for line in (ROOT/'mw.sha256').read_text().splitlines():
        digest, name = line.split('  ')
        if sha256((PAGES/name).read_bytes()).hexdigest() != digest:
            raise ValueError(name)


def load_task(page, task):
    if task not in TASKS:
        raise ValueError(task)
    url = (PAGES/'miniwob'/(task+'.html')).as_uri()
    page.goto(url)
    return url


def episode(page,task,seed,mode,touch,kernel,debug=False,motor=None,trace_factory=None):
    url = load_task(page, task)
    page.evaluate('s=>{Math.seedrandom(String(s));core.setDataMode("test");core.startEpisodeReal()}',seed)
    pol = Policy(mode,kernel)
    if trace_factory:
        pol.trace = trace_factory()
    before = kernel.native_calls
    actions = []
    end = 'limit'
    done, raw = False, None
    for _ in range(16):
        if page.url != url:
            raise RuntimeError('page changed')
        data = page.evaluate(OBSERVE)
        rgb = None
        if 'colored box' in data['q'] or 'shades of' in data['q']:
            image = page.screenshot(clip={'x':0,'y':0,'width':160,'height':210},scale='css')
            rgb = np.asarray(Image.open(BytesIO(image)).convert('RGB'))
            data['nodes'],data['p'] = [],[]
        action = pol.propose(data,rgb)
        if debug:
            print(task, seed, data, action, flush=True)
        if not action:
            end='abstain'
            break
        point = action.point if motor is None else motor(action.point)
        x,y=point
        if not (0<=x<165 and 50<=y<VIEW['height']):
            end='outside'
            break
        actions.append([action.role,x,y,action.score,action.n])
        if touch:
            page.touchscreen.tap(x,y)
        else:
            page.mouse.click(x,y)
        if action.text is not None:
            if page.evaluate("document.activeElement.matches('#area input[type=text]')"):
                page.keyboard.press('Control+a')
                page.keyboard.insert_text(action.text)
        if action.key[0]=='section':
            page.wait_for_function("!window.jQuery || !jQuery(':animated').length",timeout=3000)
        pol.acknowledge(action)
        done,raw = page.evaluate('[WOB_DONE_GLOBAL, WOB_RAW_REWARD_GLOBAL]')
        if done:
            end='terminal'
            break
    return dict(task=task,seed=seed,mode=mode,touch=touch,ok=bool(done and raw==1),end=end,
                raw=raw if done else None,vm=pol.vmcalls,lerp=kernel.native_calls-before,steps=actions)


def new_browser(p):
    b = p.chromium.launch(executable_path=os.environ.get('CHROMIUM') or None,headless=True,
                          args=['--disable-gpu','--disable-background-networking'])
    return b


def new_page(b,touch):
    ctx = b.new_context(viewport=VIEW,has_touch=touch,device_scale_factor=1,offline=True)
    ctx.route('**/*', lambda r: r.continue_() if r.request.url.startswith(PAGES.as_uri()+'/') else r.abort())
    return ctx.new_page()


def run(args):
    validate_files()
    tasks = TASKS if not args.tasks else args.tasks.split(',')
    if args.group=='dev':
        tasks=[t for t in tasks if t not in TRANSFER]
        seeds=range(args.n)
        if args.n>100:
            raise ValueError('development range')
    elif args.group=='memory':
        tasks=MEMORY
        seeds=range(41000,41020)
    else:
        seeds=range(41000,41020)
    kernel=ThetaMemory(backend='hia')
    modes = MODES[1:] if args.group=='memory' else ('full',)
    with sync_playwright() as p, open(args.out,'x') as stream:
        b = new_browser(p)
        page = new_page(b,args.touch)
        print('Chromium',b.version,'touch',args.touch,flush=True)
        for task in tasks:
            for mode in modes:
                oks = 0
                for seed in seeds:
                    r=episode(page,task,seed,mode,args.touch,kernel,args.debug)
                    oks += r['ok']
                    stream.write(json.dumps(r,separators=(',',':'))+'\n')
                    stream.flush()
                print(task,mode,oks,len(seeds),flush=True)
        b.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('group',choices=['dev','test','memory'])
    parser.add_argument('out')
    parser.add_argument('--tasks')
    parser.add_argument('--touch',action='store_true')
    parser.add_argument('--debug',action='store_true')
    parser.add_argument('--n',type=int,default=3)
    run(parser.parse_args())
