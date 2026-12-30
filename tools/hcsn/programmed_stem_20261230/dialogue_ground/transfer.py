"""Frozen source transfer. All public answers stay outside the model, including older frames."""
from collections import Counter,defaultdict
from pathlib import Path
import sys,json,argparse,zlib
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from dialogue_ground import old as O,run as T,source as A
from context_transfer.model import need,key
from dialogue_state.normalize import norm

BASE='66f97c501b9bbaeef9fb1dce051f7fb12f3a376cb2967cc0774aca06d3e7b749'
NAMES=('transfer.py','TRANSFER_ZH.md','SOURCE.json','source.py','DECISIONS.json','RESULTS.json','TEST.json','LOCK.json')
PANELS=('entry','complete','novel','all_single','multi','away','other','state_proxy')
WANTED=('restaurant-booktime','restaurant-name','restaurant-area')
MISSING={'','none','not mentioned','notmentioned','dontcare',"don't care",'do not care','dont care','any','unknown','?'}


def verify(pin):
    T.verify(BASE)
    h=O.save('HOLDOUT_LOCK',pin is None,base=BASE,sha256={k:T.dig(k) for k in NAMES})
    need(pin is None or pin==h)
    return h


def annotate(dialogue):
    # Only USER frames enter scoring metadata. SYSTEM annotations are never read.
    records=[]
    for row in dialogue['turns']:
        role=row['speaker']
        need(role in ('SYSTEM','USER'))
        frame={'active':[],'booking':False,'values':[None,[],[],[]]}
        if role=='USER':
            for f in row.get('frames',[]):
                service=f['service']
                state=f.get('state') or {}
                intent=norm(state.get('active_intent') or '')
                if intent not in MISSING:
                    frame['active'].append((service,intent))
                if service=='restaurant':
                    values=state.get('slot_values') or {}
                    frame['booking']=intent=='book_restaurant'
                    frame['values']=[None]+[[v for v in values.get(k,[]) if norm(v) not in MISSING] for k in WANTED]
        records.append((role,row['utterance'],frame))
    return records


def inventory(bank):
    # Exact transcript and current-text filtering uses all roles on all fixed SGD splits.
    transcripts,users=O.tokens_all(bank)
    all_words=set(users)
    for _,_,body in bank.values():
        for r,x,_ in json.loads(zlib.decompress(body)):
            if r=='SYSTEM':
                all_words.add(O.S.digest(key(x)))
    return transcripts,all_words


def select(bank):
    prior,old=inventory(bank)
    names=set()
    existing=set()
    earlier=set()
    seen=defaultdict(set)
    rows={split+'.'+panel:[] for split in ('test','dev') for panel in PANELS}
    sizes=defaultdict(Counter)
    filters=defaultdict(Counter)
    raw={}
    heldout=set()
    for split,path,h,items in A.public():
        raw[path]=h
        if split=='schema':
            continue
        if split=='dev' and heldout:
            earlier.update(heldout)
            heldout.clear()
        c=sizes[split]
        for d in items:
            c['dialogues']+=1
            records=annotate(d)
            c['turns']+=len(records)
            ident=d['dialogue_id']
            digest=O.S.signature(records)
            tokens=[O.S.digest(key(x)) for _,x,_ in records]
            if split=='test':
                heldout.update(tokens)
            duplicate=ident in names or digest in prior or digest in existing
            c['duplicate_id']+=int(ident in names)
            c['sgd_transcript']+=int(digest in prior)
            c['repeated_transcript']+=int(digest in existing)
            names.add(ident)
            existing.add(digest)
            if duplicate:
                c['rejected_dialogues']+=1
                continue
            c['unique']+=1
            bids=[]
            pos=[]
            full=[]
            proxy=[]
            others=[]
            scope=tuple(tuple(service for service,_ in f['active']) for _,_,f in records)
            def emit(tag,j):
                panel=split+'.'+tag
                count=filters[panel]
                count['candidates']+=1
                if tokens[j] in old:
                    count['sgd_text']+=1
                    return
                if tokens[j] in earlier:
                    count['test_text']+=1
                    return
                prefix=any(x in old or x in earlier for x in tokens[:j])
                if tag=='novel' and prefix:
                    count['prefix_overlap']+=1
                    return
                if tokens[j] in seen[panel]:
                    count['same_panel_text']+=1
                    return
                seen[panel].add(tokens[j])
                count['kept']+=1
                count['prior_history_wording']+=int(prefix)
                hist=tuple((r,x) for r,x,_ in records[:j])
                _,x,f=records[j]
                task='state_proxy' if tag=='state_proxy' else 'book_restaurant' if f['booking'] else 'other'
                count['proxy_without_booking']+=int(tag=='state_proxy' and not f['booking'])
                count['complete_without_history_overlap']+=int(task!='other' and all(f['values'][1:]) and not prefix)
                rows[panel].append((hist,x,(split,'restaurant',task,f['values'],scope[:j+1])))
            for j,(r,x,f) in enumerate(records):
                if r!='USER':
                    continue
                c['user']+=1
                active=len(f['active'])
                c['single' if active==1 else 'multiple' if active else 'inactive']+=1
                if all(f['values'][1:]):
                    proxy.append(j)
                    c['all_three_state']+=1
                if f['booking']:
                    c['booking_turns']+=1
                    bids.append(j)
                    if active==1:
                        pos.append(j)
                        emit('all_single',j)
                        if all(f['values'][1:]):
                            full.append(j)
                    else:
                        emit('multi',j)
                elif active==1:
                    others.append(j)
            c['with_booking_any']+=int(bool(bids))
            c['booking_only_multi']+=int(bool(bids and not pos))
            c['booking_no_full']+=int(bool(pos and not full))
            c['with_complete']+=int(bool(full))
            if pos:
                emit('entry',pos[0])
                if full:
                    emit('complete',full[0])
                    emit('novel',full[0])
                away=next((j for j in others if j>pos[0]),None)
                if away is not None:
                    emit('away',away)
            elif not bids and others:
                emit('other',others[-1])
            if proxy:
                emit('state_proxy',proxy[0])
    for name,values in rows.items():
        c=filters[name]
        need(c['candidates']==sum(c[q] for q in ('kept','sgd_text','test_text','prefix_overlap','same_panel_text')))
        need(c['kept']==len(values))
    return rows,dict(inventory=sizes,panel_filter=filters,files=raw,
                     sgd_transcripts=len(prior),sgd_turn_texts=len(old),prior_test_texts=len(earlier))


def replay(bank,pin,collect=False):
    verify(pin)
    rows,counts=select(bank)
    roster=O.save('HOLDOUT_SPLIT',collect,lock=pin,**counts)
    return T.measure(rows,pin,collect,'HOLDOUT_',verify,roster)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('data',type=Path)
    p.add_argument('--lock',required=True)
    args=p.parse_args()
    verify(args.lock)
    bank,_,_=O.S.restore(args.data)
    replay(bank,args.lock)
