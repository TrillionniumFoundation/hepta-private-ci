"""Opt-in local host hook. One trusted supervisor, four sources, two independent readers."""
import argparse
from contextlib import closing
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'adapter'))
from demo import Peers,Blocked
from node import bounded,check

def strict(pairs):
    obj=dict(pairs)
    check(len(pairs)==len(obj),'duplicate key')
    return obj

def shape(obj,names):
    check(type(obj) is dict and obj.keys()==set(names.split()),'wrong fields')

def bits(value):
    check(type(value) is str and re.fullmatch('[01]{61}',value),'expected 61 flags')
    return int(value[::-1],2)

def cmd_spec(root):
    # Tokens are variable names only. The host must not submit messages or tool arguments.
    obj=json.loads((root/'schema.json').read_bytes(),object_pairs_hook=strict)
    shape(obj,'actions flags')
    for label,n in [('actions',27),('flags',61)]:
        names=obj[label]
        check(type(names) is list and len(names)==n and
              all(type(x) is str and re.fullmatch('[a-z][a-z0-9_]{0,47}',x) for x in names)
              and len(set(names))==n,'invalid vocabulary')
    check(obj['actions'][0]=='wait','action zero is wait')
    return obj,hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode()).hexdigest()

class Stream:
    def __init__(self,root,create):
        self.root=Path(root).resolve(strict=True)
        self.words,self.schema=cmd_spec(self.root)
        self.lock=open(self.root/'stream.lock','a+')
        fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.peers=Peers(self.root)
        try:
            binding=self.root/'schema.sha256'
            if create:
                with binding.open('x') as f:
                    f.write(self.schema)
            check(binding.read_text()==self.schema,'vocabulary changed')
            for who in self.peers.nodes:
                self.peers.boot(who,create)
            if not create:
                self.recover()
        except BaseException:
            self.close()
            raise

    def close(self):
        try:
            self.peers.close()
        finally:
            self.lock.close()

    def recover(self):
        pending=set()
        for i in range(4):
            with closing(sqlite3.connect((self.root/f'home{i}.db').as_uri()+'?mode=ro',uri=True)) as db:
                pending.update(k for k, in db.execute("select id from permits where state='open'"))
        for key in sorted(pending):
            state,absent=self.peers.ask('r'+key.split('/')[0],'settle',key)
            check(not absent and state in ('aborted','consumed'),'recovery incomplete')

    def handle(self,obj):
        common='op source user generation '
        check(type(obj) is dict,'expected object')
        op=obj.get('op')
        fields={'grant':'role','retire':'role','status':'','observe':'events',
                'terminal':'outcomes','predict':'reader request flags'}
        check(type(op) is str and op in fields,'unknown event')
        shape(obj,common+fields[op])
        s=bounded(obj['source'],4)
        who='p'+str(s)
        u=bounded(obj['user'])
        g=bounded(obj['generation'])
        call=self.peers.ask
        if op in ['grant','retire']:
            role=obj['role']
            check(role in ('user','provider'),'actor')
            return call(who,op,u,g,role)
        if op=='status':
            return call(who,'status',u,g)
        if op=='predict':
            slot=bounded(obj['reader'],2)
            seq=bounded(obj['request'])
            check(type(obj['flags']) is list and 1<=len(obj['flags'])<=1024,'probe size')
            probes=[bits(b) for b in obj['flags']]
            # Supervisor serializes all host commands, including grants and revocations.
            with closing(sqlite3.connect((self.root/f'home{s}.db').as_uri()+'?mode=ro',uri=True)) as db:
                grant=db.execute('select g,user_ok,provider_ok,retired from rights where u=?',(u,)).fetchone()
                check(grant==(g,1,1,0),'both current grants required')
            result=call('r'+str(slot),'read',f'{slot}/{s}/{u}/{g}/{seq}',probes,False)
            return dict(actions=[self.words['actions'][i] for i in result['actions']],
                        model=result['model'],revisions=result['revisions'],count=result['count'],
                        terminals=result['terminals'],schema=self.schema)
        is_event=op=='observe'
        payload=obj['events' if is_event else 'outcomes']
        check(type(payload) is list and 1<=len(payload)<=1024,'batch size')
        rows=[]
        for item in payload:
            if is_event:
                shape(item,'id flags action episode')
                anchor=None if item['episode'] is None else bounded(item['episode'])
                rows.append([u,g,bounded(item['id']),bits(item['flags']),
                             self.words['actions'].index(item['action']),anchor])
            else:
                shape(item,'anchor success turns')
                rows.append([u,g,bounded(item['anchor']),bounded(item['success'],2),bounded(item['turns'],65)])
        return call(who,'observe' if is_event else 'feedback',rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('state',type=Path)
    p.add_argument('--create',action='store_true')
    args=p.parse_args()
    os.umask(0o077)
    with closing(Stream(args.state,args.create)) as stream:
        for line in sys.stdin.buffer:
            try:
                check(len(line)<=262144,'batch too large')
                obj=json.loads(line,object_pairs_hook=strict)
                answer=dict(ok=True,result=stream.handle(obj))
            except (TypeError,ValueError,RecursionError,Blocked):
                # Do not echo rejected payloads.
                answer=dict(ok=False,result=None)
            print(json.dumps(answer,separators=(',',':')),flush=True)

if __name__=='__main__':
    main()
