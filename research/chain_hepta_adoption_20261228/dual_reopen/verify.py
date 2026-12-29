"""Replay identities, reordering, decisions, and score differences. No windows needed."""
from argparse import ArgumentParser
from base64 import b64decode
from hashlib import sha256
from pathlib import Path
from struct import iter_unpack
import json
import math

PROBE='7468788dd8e55e1deca1a351a1c72d13a5f5399de17177d86b68761d6b0876c2'
EXPORT='74e4ce34e69e11488fea87e758752bbd9770cf3f94f228a1fa666f719e640f6f'
MODEL='ec29ebe0b4f0bb0bf7c5f7689ee561a01bac8209c7cf00c457ed247e49a04b5d'
DENSE='5ddc5c4b90f03ca25e173fe5d10bb4fccaf03b49944d72cef8858efe4622ad84'
SOURCE=[
 'c7b2b5ee10ec0214de772a67273d55a1c23aa98d797b02f16c3c1a651ea5e8db',
 '9b53c0b9d588eacf09b7d3a4faae4b2a2e194970df6730f7df2a307940e281c9',
 '74dc831eb79370dca086610fe17c444937dde2be021dc359b3cb6ba1cdcf1317',
 '06b53742c7677dcfac0a47a5a1a776ab028f1f00e0da02f1bca8d00a7d9a21fb']


def sha(raw):
    return sha256(raw).hexdigest()


def need(ok, why):
    if not ok:
        raise ValueError(why)


def table(row):
    raw=b64decode(row['f64'],validate=True)
    need(len(raw)==19*19*8 and sha(raw)==row['scores'],'score payload')
    vals=list(iter_unpack('<19d',raw))
    need(all(math.isfinite(x) for scores in vals for x in scores),'finite scores')
    classes=[max(range(19),key=s.__getitem__) for s in vals]
    need(classes==row['pred'],'first argmax')
    return vals,raw


def validate_export(e,panel):
    need(e['export']==EXPORT and e['arrays']==SOURCE and
         e['fold']=='deb106549429f9204541c31fd51833f540b1ea8857ddb6a328147117a3322382','P319 inputs')
    need(e['packed']==MODEL and e['expanded']==DENSE,'frozen model')
    need(e['indices']==[c*480+240 for c in range(19)] and e['labels']==list(range(19)),'class and row order')
    need(e['part_bytes']==[65536,19964] and len(e['parts'])==2 and len(set(e['rows']))==19 and
         len(e['rows'])==19 and e['panel']!=e['reverse'],'panel geometry')
    need(all(len(bytes.fromhex(k))==32 for k in [e['panel'],e['reverse'],*e['rows'],*e['parts']]), 'digest sizes')
    if panel is not None:
        raw=panel.read_bytes()
        need(len(raw)==85500 and sha(raw)==e['panel'],'window payload')
        items=[raw[i:i+4500] for i in range(0,len(raw),4500)]
        need([sha(r) for r in items]==e['rows'] and sha(b''.join(reversed(items)))==e['reverse'],'row sequence')
        need([sha(raw[:65536]),sha(raw[65536:])]==e['parts'],'byte ranges')
    table(e)


def ordered(d,e):
    need(d['probe']==PROBE and len(d['trials'])==2 and d['python'][0]==3,'worker')
    prior=0
    ticks=[]
    rows=[]
    for i,z in enumerate(d['trials']):
        r=z['result']
        need(prior<z['start']<r['start']<r['ready']<r['end']<z['stop'] and
             z['stop']-z['start']<90*10**9,'one local process at a time')
        prior=z['stop']
        need(all(r[key]==e[key]for key in ('packed','expanded','panel','norm')),'same normalized inputs')
        need(r['order']==(list(range(18,-1,-1))if i else list(range(19))),'read direction')
        need(r['input_order']==e['reverse' if i else 'panel'],'input stream digest')
        _,raw=table(r)
        need(sha(b''.join(raw[k*152:(k+1)*152] for k in r['order']))==r['score_order'],'score stream digest')
        ticks.append(dict(input_ns=r['ready']-r['start'],calculate_ns=r['end']-r['ready'],
                          process_ns=z['stop']-z['start']))
        rows.append(r)
    need(all(rows[0][key]==rows[1][key] for key in ('norm','features','scores','f64','pred')),
         'byte-exact reread within host')
    return rows[0],dict(python=d['python'],ordered_passes=ticks,reopened_equal=True)


def gap(s):
    a,b=sorted(s,reverse=True)[:2]
    return a-b


def compare(left,right):
    a,x=table(left)
    b,y=table(right)
    errors=[max(abs(u-v) for u,v in zip(s,t)) for s,t in zip(a,b)]
    margins=[gap(s) for s in a]
    changed=[i for i in range(19) if left['pred'][i]!=right['pred'][i]]
    stable=[i for i in range(19) if margins[i]>2*errors[i]]
    need(not (set(stable)&set(changed)),'margin certificate')
    return dict(max_abs=max(errors),max_window=errors.index(max(errors)),
                same_score_bytes=x==y,same_feature_bytes=left['features']==right['features'],
                agreement=19-len(changed),changed=changed,strict_gap_witnesses=len(stable),
                same_score_scalars=sum(x[j:j+8]==y[j:j+8] for j in range(0,len(x),8)),
                max_row_error=errors)


def summarize(r):
    vals,_=table(r)
    return dict(predictions=r['pred'],hits=sum(c==i for i,c in enumerate(r['pred'])),
                minimum_winning_margin=min(map(gap,vals)),first_class=r['pred'][0],
                features=r['features'],scores=r['scores'])


def relay_receipt(log,e):
    rec=json.loads(log.read_bytes())
    need((rec['host'],rec['to'],rec['name'],rec['bytes'],rec['expected'])==
         ('desktop','rog','panel.f32',85500,e['panel']),'projection handoff')
    cursor=0
    for line,sz,part in zip(rec['logs'],e['part_bytes'],e['parts'],strict=True):
        need(line==dict(at=cursor,count=sz,sha=part),'contiguous transfer')
        cursor+=sz
    need(cursor==85500,'terminal offset')
    return dict(receipt=sha(log.read_bytes()),piece_B=e['part_bytes'],delivered_B=cursor)


def verify(path_a,path_b,path_c,panel):
    files=[p.read_bytes() for p in (path_a,path_b,path_c)]
    e,a,b=map(json.loads,files)
    validate_export(e,panel)
    source,x=ordered(a,e)
    peer,y=ordered(b,e)
    return dict(receipt_sha256=list(map(sha,files)),model=MODEL,dense=DENSE,panel=e['panel'],norm=e['norm'],
        rows=19,classes=19,panel_bytes=85500,score_scalars=361,selected_fold_offsets=list(range(0,2280,120)),
        fft=summarize(e),source={**x,**summarize(source)},peer={**y,**summarize(peer)},
        source_vs_peer=compare(source,peer),fft_vs_source=compare(e,source),fft_vs_peer=compare(e,peer))


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('export',type=Path,nargs='?',default=Path('export.json'))
    p.add_argument('a',type=Path,nargs='?',default=Path('desktop.json'))
    p.add_argument('b',type=Path,nargs='?',default=Path('rog.json'))
    p.add_argument('--panel',type=Path)
    p.add_argument('--relay',type=Path)
    q=p.parse_args()
    result=verify(q.export,q.a,q.b,q.panel)
    relay=q.relay if q.relay else q.export.with_name('relay.json')
    if q.relay or relay.is_file():
        result['relay']=relay_receipt(relay,json.loads(q.export.read_bytes()))
    print(json.dumps(result,sort_keys=True,indent=1,allow_nan=False))
