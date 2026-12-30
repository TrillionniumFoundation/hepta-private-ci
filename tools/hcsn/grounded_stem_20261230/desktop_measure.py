"""Single-step desktop grounding, original baseline and real dense ACT controls. No actions sent."""
from collections import Counter
from hashlib import sha256
from pathlib import Path
import argparse
import gzip
import itertools
import json
import sys
import tarfile
import urllib.request

import desktop_expand as tree
import desktop_physical as physical
import bound_desktop as source
import bound_eval as baseline
from bound_eval import digest, wire, status, hit, changes
from bound_action import BoundChild
from policy import ThetaMemory, hia_action

NEW='20261118T050027-0004'
NEW_PINS={NEW+'.a11y.tar':'64f3587f89d5c4996919547d79dcc52ee4da0db33ac36197e0a24478ea2120c5',
          NEW+'.jsonl':'9e8037f99a091a7496a6583f0492b730ea4aaaf224a1eaf1962c05e74dc953dc'}
MODES=('Legacy16','Scale16','Strict16','Wide64','Title64','Strict64')
COVER=('Legacy16','Scale16','Extended64','AllVisible')
SLOTS=(('Strict16',1,2048),('Wide64',0,1024),('Title64',0,2048),('Strict64',1,2048))


def need(ok,why):
    if not ok:
        raise ValueError(why)


def checked(root,path,download):
    if path not in NEW_PINS:
        return source.ensure(root,path,download)
    file=root/path
    if download and not file.exists():
        root.mkdir(exist_ok=True,parents=True)
        with urllib.request.urlopen(source.URL+path,timeout=120) as r:
            raw=r.read(64<<20)
        need(sha256(raw).hexdigest()==NEW_PINS[path],'unexpected new shard')
        with file.open('xb') as f:
            f.write(raw)
    need(sha256(file.read_bytes()).hexdigest()==NEW_PINS[path],'new shard mismatch')
    return file


def read_cases(root,fresh,download):
    name=NEW if fresh else source.EVAL
    prior=[source.DEV,source.EVAL] if fresh else [source.DEV]
    seen=set()
    for shard in prior:
        with checked(root,shard+'.jsonl',download).open('rb') as f:
            seen.update(json.loads(line)['meta']['dhash'] for line in f)
    data=checked(root,name+'.jsonl',download)
    archive=checked(root,name+'.a11y.tar',download)
    selected,eligible=source.index(data,seen)
    positions=dict(selected)
    out={}
    with data.open('rb') as f,tarfile.open(archive,'r:') as a:
        for i,line in enumerate(f):
            if i not in positions:
                continue
            r=json.loads(line)
            width,height,ref=source.columns(r)
            part,member=ref.split(':',1)
            need(part==archive.name,'wrong archive')
            with a.extractfile(member) as raw:
                ui=json.loads(gzip.decompress(raw.read()))
            q=r['questions'][positions[i]]['text']
            out[i]=tree.prepare(ui,width,height,q,r['meta']['scale'])
    return [out[i] for i,_ in selected],selected,eligible


def score_labels(root,fresh,selected):
    name=NEW if fresh else source.EVAL
    positions=dict(selected)
    labels={}
    with checked(root,name+'.jsonl',False).open('rb') as f:
        for i,line in enumerate(f):
            if i in positions:
                q=json.loads(line)['questions'][positions[i]]
                need(type(q['present']) is bool and q['present']==(q['box'] is not None),'annotation')
                labels[i]=(q['kind'],q['box'])
    return [labels[i] for i,j in selected]


def check_hia_cube():
    corners=list(itertools.product((0,1),repeat=physical.D))
    compared=0
    for j,w in enumerate(tree.HEADS):
        for k in range(0,len(corners),32):
            batch=corners[k:k+32]
            choice,scores=hia_action.choose(batch,w,tree.MINIMUM[j],1)
            expected=[sum(x*y for x,y in zip(bits,w,strict=True)) for bits in batch]
            need(scores==expected and choice==tree.pick(expected,tree.MINIMUM[j]),'HIA cube')
            compared+=len(scores)
    return compared


def legacy(item,kernel):
    action=BoundChild('full',kernel).propose(item['obs'])
    if action is None:
        return None,None
    point=list(action.point)
    v=next(i for i,p in enumerate(item['raw']) if p==point)
    scaled=item['converted'][v]
    safe=0<=scaled[0]<item['width'] and 0<=scaled[1]<item['height']
    return point+[action.text],scaled+[action.text] if safe else None


def decisions(items,scores):
    kernel=ThetaMemory(backend='hia')
    out={name:[] for name in MODES}
    gates=cursor=0
    for item in items:
        a,b=legacy(item,kernel)
        out['Legacy16'].append(a)
        out['Scale16'].append(b)
        length=len(item['bits'])
        rows=scores[cursor:cursor+length]
        need(len(rows)==length,'missing physical row')
        cursor+=length
        for name,head,minimum in SLOTS:
            count=item['cut'] if name=='Strict16' else length
            values=[r[head] for r in rows[:count]]
            if not values:
                out[name].append(None)
                continue
            # Only actual decoded numbers enter HIA. Recomputations are assertions.
            index,returned=hia_action.choose([[x] for x in values],[1],minimum,1)
            gates+=1
            need(values==returned and index==tree.pick(values,minimum),'HIA selection changed')
            out[name].append(None if index<0 else list(item['all_xy'][index])+[None])
    need(cursor==len(scores),'spare physical rows')
    return out,gates


def covers(points,box):
    return any(hit([x,y,None],box,True) for x,y in points)


def report(items,outputs,labels,seal):
    n=len(items)
    need(len(labels)==n and n>0 and tuple(outputs)==MODES and all(len(v)==n for v in outputs.values()),
         'incomplete predictions')
    need(seal==digest([digest(items),outputs]),'seal mismatch')
    outcomes={mode:[status(a,b,True) for a,(_,b) in zip(pred,labels,strict=True)]
              for mode,pred in outputs.items()}
    controls=[]
    for item,(_,b) in zip(items,labels,strict=True):
        visible=item['all_xy']
        corrected=visible[:item['cut']]
        need(item['cut']<=len(item['bits'])==min(len(visible),64),'inconsistent capacities')
        controls.append([covers(points,b) for points in (item['raw'],corrected,visible[:64],visible)])
    def subset(idx):
        pos=sum(labels[i][1] is not None for i in idx)
        counts=dict(zip(COVER,[sum(controls[i][j] for i in idx) for j in range(4)],strict=True))
        methods={}
        for mode,out in outcomes.items():
            c=Counter(out[i] for i in idx)
            need(c['exception']==0 and c['correct_action']+c['wrong_action']+c['missed_action']==pos,
                 'decision denominator')
            col={'Legacy16':0,'Scale16':1,'Strict16':1}.get(mode,2)
            ceiling=counts[COVER[col]]
            need(c['correct_action']<=ceiling,'impossible centre outside supplied candidates')
            methods[mode]=dict(hit=c['correct_action'],wrong=c['wrong_action'],miss=c['missed_action'],
                false_activation=c['false_action'],stopped=c['correct_reject'],
                correct=c['correct_action']+c['correct_reject'],unreachable=pos-ceiling,
                reachable_failures=ceiling-c['correct_action'])
        return dict(n=len(idx),present=pos,absent=len(idx)-pos,centre_coverage=counts,models=methods)
    return dict(all_cases=subset(range(n)),by_kind={k:subset([i for i,x in enumerate(labels) if x[0]==k])
                                                   for k in sorted({x[0] for x in labels})},
                by_scale={str(k):subset([i for i,x in enumerate(items) if x['scale']==k])
                          for k in sorted({x['scale'] for x in items})},
                strict_vs={m:changes(outcomes['Strict64'],outcomes[m]) for m in MODES[:-1]},
                controls_digest=digest(controls),outcomes_digest=digest(outcomes))


def diagnose_seen(root,items,selected,labels):
    """Use the annotated element index only for retrospective missing-centre attribution."""
    grid={i:(j,c,box) for (i,j),c,(_,box) in zip(selected,items,labels,strict=True)
          if box is not None and not covers(c['raw'],box)}
    reasons=Counter()
    data=checked(root,source.EVAL+'.jsonl',False)
    archive=checked(root,source.EVAL+'.a11y.tar',False)
    with data.open('rb') as f,tarfile.open(archive,'r:') as a:
        for i,line in enumerate(f):
            if i not in grid:
                continue
            j,item,box=grid[i]
            r=json.loads(line)
            q=r['questions'][j]
            with a.extractfile(r['a11y'].split(':')[1]) as raw:
                ui=json.loads(gzip.decompress(raw.read()))
            parents={n['i']:n for n in ui['nodes']}
            n=parents[q['meta']['el']]
            x,y,w,h=n['box']
            point=[int(x+w/2),int(y+h/2)]
            actual=[int((x+w/2)*item['scale']),int((y+h/2)*item['scale'])]
            need(covers([actual],box),'annotated geometry')
            if not covers([point],box):
                reasons['scale']+=1
            elif not {'showing','visible'}<=set(n['states']):
                reasons['state']+=1
            else:
                old,popup=tree.selectable(ui,r['W'],r['H'],q['text'],r['meta']['scale'])
                identity=(*point,source.text(n['name']))
                if identity in old:
                    reasons['old_shortlist']+=1
                elif identity in popup:
                    reasons['popup']+=1
                else:
                    reasons['other']+=1
    need(sum(reasons.values())==len(grid),'incomplete attribution')
    return reasons


def run(args):
    root=args.root
    baseline.check(args.vm)
    items,selected,eligible=read_cases(root,args.fresh,args.download)
    w,c,info=physical.make(args.weights)
    info['cube']=physical.verify_cube(w,c)
    info['cube']['hia_readouts']=check_hia_cube()
    bits=[row for item in items for row in item['bits']]
    print('physical rows',len(bits),file=sys.stderr,flush=True)
    scores,info['panel']=physical.forward(w,c,bits)
    outputs,info['hia_gates']=decisions(items,scores)
    seal=digest([digest(items),outputs])
    print('sealed',len(selected),seal,file=sys.stderr,flush=True)
    labels=score_labels(root,args.fresh,selected)
    result=report(items,outputs,labels,seal)
    if not args.fresh:
        result['old_gap_reasons']=diagnose_seen(root,items,selected,labels)
    return dict(schema='hepta.research.desktop.expand.v1',revision=source.REVISION,
                source=NEW if args.fresh else source.EVAL,eligible=eligible,selection=digest(selected),
                input_digest=digest(items),prediction_digest=digest(outputs),seal=seal,physical=info,
                results=result,device_actions=0,production_authority=False)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True)
    parser.add_argument('--vm',type=Path,required=True)
    parser.add_argument('--weights',type=Path,required=True)
    parser.add_argument('--fresh',action='store_true',help='only after preregistration')
    parser.add_argument('--download',action='store_true')
    print(json.dumps(run(parser.parse_args()),sort_keys=True,indent=2,allow_nan=False))
