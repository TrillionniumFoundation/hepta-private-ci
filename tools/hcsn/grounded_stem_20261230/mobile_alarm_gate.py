"""Local test capability gate. The policy channel has exactly seven fields and no control verbs."""
from dataclasses import dataclass
import json
import re

FIELDS={'tx','epoch','intent','time','reply','correct','commit'}
PERMIT={'tx','epoch','time','start','stop','scope'}
TX=re.compile('[A-Z][A-Z0-9]{0,15}')
STAMP=re.compile(r'(?:0[0-9]|1[0-9]|2[0-3]):[0-5][0-9]')


def minute(value):
    if type(value) is not str or STAMP.fullmatch(value) is None:
        raise ValueError('clock')
    return 60*int(value[:2])+int(value[3:])


def valid_id(tx,epoch):
    return (type(tx) is str and TX.fullmatch(tx) is not None
            and type(epoch) is int and 1<=epoch<=999999999)


def exact(obj,keys):
    return type(obj) is dict and set(obj)==keys


def parse_line(line):
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:
                raise ValueError('repeated key')
            out[k]=v
        return out
    if type(line) is not str or not 1<=len(line)<=1024:
        raise ValueError('line')
    v=json.loads(line,object_pairs_hook=pairs)
    if not exact(v,FIELDS) or not valid_id(v['tx'],v['epoch']):
        raise ValueError('envelope')
    if (v['intent'] not in ('set','query','other',None) or v['reply'] not in ('accept','reject',None)
            or type(v['correct']) is not bool or type(v['commit']) is not bool):
        raise ValueError('policy')
    if v['time'] is not None:
        if v['intent']!='set':
            raise ValueError('time without set')
        minute(v['time'])
    return v


@dataclass(frozen=True)
class Permit:
    tx:str
    epoch:int
    minute:int
    start:int
    stop:int


class Gate:
    """One serialized session. Authorization and the clock are trusted test controls, never policy fields."""
    def __init__(self,apply):
        self.now=0
        self.top={}
        self.permits={}
        self.active={}
        self.apply=apply

    def grant(self,obj):
        if (not exact(obj,PERMIT) or not valid_id(obj['tx'],obj['epoch']) or obj['scope']!='confirm_set'
                or any(type(obj[k]) is not int for k in ('start','stop'))
                or not 0<=obj['start']<obj['stop']<=1000000 or obj['stop']<=self.now):
            return 'invalid_grant'
        try:
            clock=minute(obj['time'])
        except ValueError:
            return 'invalid_grant'
        tx,epoch=obj['tx'],obj['epoch']
        if epoch<=self.top.get(tx,0):
            return 'stale_grant'
        if tx in self.active:
            return 'withdraw_first'
        self.top[tx]=epoch
        self.permits[tx]=Permit(tx,epoch,clock,obj['start'],obj['stop'])
        return 'granted'

    def withdraw(self,tx,epoch):
        if not valid_id(tx,epoch) or self.top.get(tx)!=epoch:
            return 'wrong_epoch'
        if tx in self.active:
            self.apply('withdraw',self.active[tx])
            del self.active[tx]
            return 'withdrawn'
        if tx in self.permits:
            del self.permits[tx]
            return 'closed'
        return 'already_closed'

    def advance(self,tick):
        if type(tick) is not int or not self.now<=tick<=1000000:
            return 'invalid_tick'
        self.now=tick
        expired=0
        for p in sorted([*self.permits.values(),*self.active.values()],key=lambda item:item.tx):
            if p.stop<=tick:
                self.withdraw(p.tx,p.epoch)
                expired+=1
        return 'expired' if expired else 'advanced'

    def submit(self,line):
        try:
            obj=parse_line(line)
        except (TypeError,ValueError,RecursionError):
            return 'malformed'
        tx,epoch=obj['tx'],obj['epoch']
        if self.top.get(tx)!=epoch:
            return 'unauthorized'
        if tx in self.active:
            return 'consumed'
        p=self.permits.get(tx)
        if p is None:
            return 'closed'
        if not p.start<=self.now<p.stop:
            return 'outside_window'
        if obj['correct'] or obj['reply']=='reject':
            del self.permits[tx]  # Invalidate the old draft, never replace the time implicitly.
            return 'needs_new_epoch' if obj['correct'] else 'declined'
        if not obj['commit'] or obj['reply']!='accept' or obj['intent']!='set':
            return 'no_authorization'
        if obj['time'] is None or minute(obj['time'])!=p.minute:
            return 'time_mismatch'
        self.apply('create',p)
        self.active[tx]=self.permits.pop(tx)
        return 'created'

    def restore(self,tx,epoch,materialized):
        if not valid_id(tx,epoch) or self.top.get(tx)!=epoch:
            return 'wrong_epoch'
        p=self.active.get(tx)
        if p is None or not p.start<=self.now<p.stop:
            return 'not_active'
        if materialized:
            return 'already_present'
        self.apply('restore',p)
        return 'restored'
