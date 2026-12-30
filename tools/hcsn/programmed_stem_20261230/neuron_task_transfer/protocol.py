"""Read only the locked native trace. Neither acceptance nor an acknowledgment grants authority."""
from pathlib import Path
from hashlib import sha256
from itertools import combinations,product
from collections import Counter
import json
import sys
ROOT=Path(__file__).resolve().parent
BASE=ROOT.parent/'neuron_task'
sys.path.insert(0,str(ROOT.parent))
from neuron_task import events as E
from calendar_form.verify import expected
from calendar_form.contract import canonical,require,digest,envelope


PINS={
    'LOCK':'6b2dfbb5d1da2495d2315f17746198a6f0383bfdce803d5f15d576b99f9bd36b',
    'NATIVE':'e03c32b44ec342bf5cd9084a2990d424e9a8e1aede1ab93da676b3a9b7139cd6',
    'GUI':'8d1a01ce2d3b164330e3965c4348cf9c28c931e96fac2549e0b6018e0117f2f1',
    'RESULTS':'0730eb1de1aad51dc92bd353215d9df94dd69b305e1084886111d3f362fa99f7',
}


def h(raw):
    return sha256(raw).hexdigest()


def verify():
    for name,pin in PINS.items():
        require(h((BASE/(name+'.json')).read_bytes())==pin)
    for path,d in json.loads((BASE/'LOCK.json').read_bytes())['files'].items():
        require(h((BASE/path).read_bytes())==d)
    for path,d in json.loads((BASE/'LOCK.json').read_bytes())['form'].items():
        require(h((ROOT.parent/'calendar_form'/path).read_bytes())==d)
    native=json.loads((BASE/'NATIVE.json').read_bytes())['native']
    gui=json.loads((BASE/'GUI.json').read_bytes())['receipt']
    raw,meta,_=E.packets()
    rt=native['runtime']
    require(h(raw)==native['source'] and len(raw)==221184)
    require(rt['ticks']==rt['forced_abstention']==rt['sparse_matches_drive']==96 and not rt['authority_grants'])
    require(native['authority']=='DENY_ALL' and native['external_actions']==0)
    classes=native['classes']
    require([lane[1] for row in classes for lane in row]==E.readback(raw))
    proposals=E.decisions(meta,classes,0,raw)
    require(proposals==E.decisions(meta,classes,1,raw))
    accepted=[p for p in proposals if p['status']=='draft']
    require(len(accepted)==20)
    return accepted,gui,classes,meta


def risk():
    accepted,_,classes,metadata=verify()
    report={}
    for method in (0,1):
        by={}
        for size in (1,2):
            total=Counter()
            for p in accepted:
                i=p['index']
                m=metadata[i]
                original=[a[method] for a in classes[i]]
                for axes in combinations(range(3),size):
                    for alt in product(range(10),repeat=size):
                        if any(original[k]==v for k,v in zip(axes,alt)):
                            continue
                        changed=original.copy()
                        for k,v in zip(axes,alt):
                            changed[k]=v
                        total['trials']+=1
                        if E.proposal(m,changed)=='draft':
                            require(changed[0]!=original[0] and changed[1]==original[1])
                            total['wrong_admitted']+=1
                            bucket=('undo' if changed[0]==6 else 'query' if changed[0] in (1,4) else 'mutation_request')
                            total[bucket]+=1
            by[str(size)]=dict(total,wrong_admitted=total['wrong_admitted'])
        report[E.METHODS[method]]=by
    require(report['weighted']==report['direct'])
    return report


def pack(rows):
    def time(label):
        return label.replace(':','').replace('-','') if label else '-'
    return ','.join('@'.join([row['id'],row['title'][-1],time(row['start_utc']),time(row['end_utc'])]) for row in rows)


def plans():
    actions,old,_,_=verify()
    plans=[]
    for s in (1,2):
        items=[p for p in actions if p['session']==s]
        require(len(items)==10)
        journal=b''
        serial=rev=0
        stack=[]
        rows=[]
        records=[]
        for seq in range(1,13):
            if seq<=10:
                proposal=items[seq-1]
                slot=proposal['slot']
                action=E.OPS.index(proposal['operation'])
                req=E.materialize(proposal,rows)
            else:
                slot=stack[-1][2]
                action=6
                req='undo'
            revision=rev
            guard=0
            if req=='undo':
                rows,serial,owner,guard=stack.pop()
                require(owner==slot)
                shown=rows
                outcome='undone'
                rev+=1
            else:
                if action in (2,5):
                    guard=int(req['draft']['id'][1:])
                outcome,next_serial,after,shown=expected(rows,serial,req)
                if outcome in ('added','removed'):
                    stack.append((rows,serial,slot,seq))
                    rev+=1
                rows,serial=after,next_serial
            if seq<=10:
                prev=old['sessions'][s-1]['events'][seq-1]
                require(prev==dict(index=proposal['index'],after=digest(rows),revision=rev,slot=slot,
                                   shown=len(shown),task=E.OPS[action],outcome=outcome,request=digest(req)))
            ticket=f'{s}{seq:02}{revision:02}{action}{slot}{guard:02}'
            line=f'{ticket}|{outcome}|{rev}|{serial}|{len(stack)}|{pack(shown)}|{pack(rows)}'
            journal+=line.encode('ascii')+b'\n'
            view=dict(sha256=h(journal),seq=seq,revision=rev,serial=serial,depth=len(stack),rows=rows)
            records.append(dict(ticket=ticket,receipt=line,view=view,outcome=outcome))
        require(rows==[] and not stack and serial==0)
        plans.append(records)
    return plans
