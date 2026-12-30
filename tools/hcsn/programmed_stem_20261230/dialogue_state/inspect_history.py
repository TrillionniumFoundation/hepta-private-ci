"""Read-only access to a pre-registered diagnostic arm. No decisions or execution ports."""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT.parent))
from dialogue_state import supplement as T,safe as C,model as M
from dialogue_ask.read import validate
PIN='55e55601ea91585ff6294c9b5925201d2350c7beec236debc37b24aee247fb7b'


def verify():
    T.check(PIN)


def suggest(history,text,*,mode='precise'):
    if mode not in ('explicit','revised','precise','agreement'):
        raise ValueError('unsupported arm')
    if type(history) not in (list,tuple) or len(history)>=64:
        raise ValueError('history')
    history=tuple(history)
    for role,x in (*history,('USER',text)):
        if role not in ('USER','SYSTEM'):
            raise ValueError('speaker')
        validate(x)
    old=C.replay.run(history,text)
    base=M.run(history,text,old)
    active,fields=(base['explicit'] if mode=='explicit' else C.prediction(history,text,old,base)[mode])
    if mode!='revised' and any(p and p[4].startswith('context_') for p in fields):
        raise ValueError('background evidence')
    return dict(task=4 if active else -1,mode=mode,fields=fields,
                needs_evidence=tuple(k for k,p in zip(M.FIELDS,fields,strict=True) if not p),
                needs_review=tuple(k for k,p in zip(M.FIELDS,fields,strict=True) if p),
                complete=bool(active and all(fields)),confirmed=False,authority='DENY_ALL',executed=False)
