"""Independent decoder for controlled WOZ replies. No model or HIA imports."""
import re

__all__=['parse']
K=(
 ('restaurant-bookday','dining day','用餐日','day'),
 ('restaurant-bookpeople','number of diners','用餐人数','diner'),
 ('restaurant-booktime','dining time','用餐时间','clock'),
 ('hotel-bookday','check-in day','入住日','day'),
 ('hotel-bookpeople','number of guests','入住人数','guest'),
 ('hotel-bookstay','length of stay','入住时长','night'),
 ('train-day','travel day','出发日','day'),
 ('train-bookpeople','number of passengers','乘客人数','passenger'))
EN=r'(restaurant|hotel|train)'
ZH=r'(餐厅预订|酒店入住|火车出行)'
DOC={'餐厅预订':'restaurant','酒店入住':'hotel','火车出行':'train'}
PATTERNS=(
 ('zh','confirm',re.compile(ZH+r'草稿中，(.+)。请核对这些信息。')),
 ('zh','ask',re.compile(ZH+r'草稿还缺(.+)，能补充一下吗？')),
 ('zh','correct',re.compile(r'与上一份'+ZH+r'草稿相比，(.+)。')),
 ('en','ask',re.compile(r'For the '+EN+r' draft, could you provide (.+)\?')),
 ('en','correct',re.compile(r'Compared with the previous '+EN+r' draft, (.+)\.')),
 ('en','confirm',re.compile(r'Does the '+EN+r' draft look right with (.+)\?')))
WEEK={'Monday':'monday','Tuesday':'tuesday','Wednesday':'wednesday','Thursday':'thursday',
      'Friday':'friday','Saturday':'saturday','Sunday':'sunday'}
CNW=dict(zip('一二三四五六日',WEEK.values()))


def _decode(raw,kind,zh,review):
    if kind=='day':
        if zh:
            return CNW.get(raw[1]) if len(raw)==2 and raw[0]=='周' else None
        return WEEK.get(raw)
    if kind=='clock':
        return raw if re.fullmatch(r'(?:[01][0-9]|2[0-3]):[0-5][0-9]',raw) else None
    digits=re.match(r'[1-9][0-9]?',raw)
    if not digits:
        return None
    n=digits.group()
    if int(n)>8 and not (kind=='passenger' and n in ('9','10','15')):
        return None
    if zh:
        suffix='晚' if kind=='night' else '人'
    elif kind=='night' or review:
        suffix=' '+kind+('' if n=='1' else 's')
    else:
        suffix=''
    return n if raw==n+suffix else None


def _one(piece,lang,action,spec):
    key,noun,cn,kind=spec
    zh=lang=='zh'
    if action=='ask':
        if piece==(cn if zh else 'the '+noun):
            return 'missing',None
        return None
    label='present'
    if action=='confirm':
        if zh:
            if not piece.startswith(cn+'为'):
                return None
            arg=piece[len(cn)+1:]
        elif kind in ('day','clock'):
            end=' as the '+noun
            if not piece.endswith(end):
                return None
            arg=piece[:-len(end)]
        elif kind=='night':
            if not piece.startswith('a stay of '):
                return None
            arg=piece[10:]
        else:
            arg=piece
    elif zh:
        if piece==cn+'不再列出':
            return 'removed',None
        added='新增了'+cn+'（'
        changed=cn+'改为'
        if piece.startswith(added) and piece.endswith('）'):
            label='added'
            arg=piece[len(added):-1]
        elif piece.startswith(changed):
            label='changed'
            arg=piece[len(changed):]
        else:
            return None
    else:
        start='the '+noun
        if not piece.startswith(start):
            return None
        tail=piece[len(start):]
        if tail==' is no longer listed':
            return 'removed',None
        if tail.startswith(' was added as '):
            label='added'
            arg=tail[len(' was added as '):]
        elif tail.startswith(' changed to '):
            label='changed'
            arg=tail[len(' changed to '):]
        else:
            return None
    val=_decode(arg,kind,zh,action=='confirm')
    return None if val is None else (label,val)


def parse(text):
    """Return exact language, domain, action and current-value projections or None."""
    if type(text) is not str or not 1<=len(text)<=512:
        return None
    for lang,action,pattern in PATTERNS:
        m=pattern.fullmatch(text)
        if not m:
            continue
        field,body=m.groups()
        service=DOC.get(field,field)
        if lang=='zh':
            pieces=body.split('、' if action=='ask' else '，')
        else:
            pieces=re.split(', | and ',body)
            canonical=pieces[0] if len(pieces)==1 else ', '.join(pieces[:-1])+' and '+pieces[-1]
            if canonical!=body:
                return None
        if len(pieces)>3:
            return None
        allowed=[k for k in K if k[0].split('-')[0]==service]
        items={}
        last=-1
        for piece in pieces:
            found=[]
            for i,spec in enumerate(allowed):
                value=_one(piece,lang,action,spec)
                if value is not None:
                    found.append((i,spec[0],value))
            if len(found)!=1 or found[0][0]<=last:
                return None
            last,k,v=found[0]
            items[k]=v
        return dict(service=service,lang=lang,action=action,items=items)
    return None
