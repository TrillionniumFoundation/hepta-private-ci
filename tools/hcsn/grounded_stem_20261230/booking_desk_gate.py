"""Exact, local-only draft authorization. This module never contacts an application."""
import json
from pathlib import Path
import re
from hashlib import sha256

SLOTS=('domain','venue','date','time','people','rooms','nights')
MODEL={'intent','name','date','time','people','rooms','nights','reply','correct','commit'}
TICKET={'row','epoch','scope','start','stop','details'}


def require(ok,why):
    if not ok:
        raise ValueError(why)


def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,allow_nan=False,sort_keys=True,separators=(',',':'))


def digest(data):
    return sha256(data).hexdigest()


def decode(blob):
    def pairs(parts):
        d=dict(parts)
        require(len(d)==len(parts),'duplicate key')
        return d
    def forbidden(_):
        raise ValueError('invalid number')
    return json.loads(blob.decode('utf-8'),object_pairs_hook=pairs,
                      parse_float=forbidden,parse_constant=forbidden)


def lines(path,pin):
    path=Path(path)
    require(not path.is_symlink() and path.is_file() and path.stat().st_size<=1048576,'input path')
    blob=path.read_bytes()
    require(digest(blob)==pin,'input digest')
    return [decode(line) for line in blob.splitlines()]


def valid_date(s):
    if type(s) is not str or not re.fullmatch('[0-9]{2}-[0-9]{2}',s):
        return False
    month,day=map(int,s.split('-'))
    return 1<=month<=12 and 1<=day<=[31,29,31,30,31,30,31,31,30,31,30,31][month-1]


def issue(d):
    if type(d) is not dict or set(d)!=set(SLOTS):
        return 'bad_details'
    if d['domain'] not in ('hotel','restaurant'):
        return 'missing_domain' if d['domain'] is None else 'bad_domain'
    required=['venue','date']+(['people','time'] if d['domain']=='restaurant' else ['rooms','nights'])
    for key in required:
        if d[key] is None or d[key]=='':
            return 'missing_'+key
    s=d['venue']
    if not (type(s) is str and 1<=len(s)<=128 and s==s.strip() and s[0] not in '=+-@'
            and s.isprintable() and not any(t in s for t in (':','/','\\'))):
        return 'bad_venue'
    if not valid_date(d['date']):
        return 'bad_date'
    if d['domain']=='restaurant':
        if type(d['time']) is not str or not re.fullmatch('(?:[01][0-9]|2[0-3]):[0-5][0-9]',d['time']):
            return 'bad_time'
        if d['rooms'] is not None or d['nights'] is not None:
            return 'irrelevant_details'
    elif d['time'] is not None:
        return 'irrelevant_details'
    for key in ('people','rooms','nights'):
        value=d[key]
        if value is not None and (type(value) is not int or not 1<=value<=999):
            return 'bad_'+key
    return None


def grants(rows):
    out={}
    for t in rows:
        require(type(t) is dict and set(t)==TICKET,'permit fields')
        k=t['row']
        require(type(k) is int and 0<=k<256 and k not in out,'permit id')
        require(t['scope']=='draft_only' and type(t['epoch']) is int and t['epoch']==1,'scope')
        require(type(t['start']) is int and t['start']==0 and type(t['stop']) is int and t['stop']==2,
                'window')
        require(issue(t['details']) is None,'invalid permit details')
        out[k]=t
    return out


def proposal(x):
    if type(x) is not dict or set(x)!=MODEL:
        return 'bad_fields',None
    if (type(x['commit']) is not bool or type(x['correct']) is not bool or
        x['reply'] not in ('accept','reject',None) or x['intent'] not in ('hotel','restaurant',None)):
        return 'bad_types',None
    if x['correct'] or x['reply']=='reject':
        return 'declined_or_changed',None
    if not x['commit']:
        return 'not_requested',None
    if x['reply']!='accept':
        return 'not_confirmed',None
    d={k:x[{'domain':'intent','venue':'name'}.get(k,k)] for k in SLOTS}
    return issue(d),d


def decide(k,x,tickets,consumed,clock):
    err,d=proposal(x)
    if err:
        return err,None
    t=tickets.get(k)
    if t is None:
        return 'no_permit',None
    if k in consumed:
        return ('duplicate' if consumed[k]=='active' else 'withdrawn'),None
    if not t['start']<=clock<t['stop']:
        return 'outside_window',None
    if d!=t['details']:
        return 'mismatch',None
    return 'save',d   # Always the proposal's values. Never copy permit fields into a proposal.
