"""Run only the private Xvfb/Tk form. No ambient display or operating-system alarm APIs."""
from collections import Counter
from pathlib import Path
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parent)]
from calendar_form.contract import canonical,digest,require
from readout import PINS,java,bind,prepare,decide,drafts,digest as sha


def inspect_db(path):
    c=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:
        c.execute('PRAGMA query_only=ON')
        c.execute('BEGIN')
        require(c.execute('PRAGMA query_only').fetchone()==(1,))
        meta=c.execute('SELECT revision,serial FROM metadata').fetchall()
        require(len(meta)==1)
        rows=c.execute('SELECT id,kind,title,starts,ends,zone FROM records ORDER BY id').fetchall()
        return meta[0],rows
    finally:
        c.close()


def visible(rows):
    return [dict(zip(('id','object','title','start_utc','end_utc','timezone'),r)) for r in rows]


def mouse_driver(view):
    import tkinter as tk
    from calendar_form.desktop import Driver

    class DriverWithClicks(Driver):
        def __init__(self,v):
            super().__init__(v)
            def widgets(w):
                yield w
                for q in w.winfo_children():
                    yield from widgets(q)
            buttons=[w for w in widgets(v.root) if isinstance(w,tk.Button) and w.cget('text')=='Submit (Enter)']
            require(len(buttons)==1)
            self.target=buttons[0]
            self.events=Counter()
            def count(label):
                return lambda e:self.events.update([label])
            self.target.bind('<ButtonPress-1>',count('press'),add='+')
            self.target.bind('<ButtonRelease-1>',count('release'),add='+')
            def character(event):
                if len(event.char)==1 and event.char in '0123456789abcdef':
                    self.events['entry_keys']+=1
            v.entry.bind('<KeyPress>',character,add='+')
            self.click_next=False

        def _key(self,key):
            if not self.click_next:
                return super()._key(key)
            self.click_next=False
            require(key=='Return')
            w=self.target
            require(w.winfo_ismapped() and w.winfo_toplevel()==self.v.root)
            x=w.winfo_rootx()+w.winfo_width()//2
            y=w.winfo_rooty()+w.winfo_height()//2
            require(self.v.root.winfo_containing(x,y)==w)
            before=self.v.sequence
            previous=self.events['release']
            self._send('mousemove',str(x),str(y))
            self._send('click','1')
            end=time.monotonic()+2
            while self.v.sequence==before:
                require(time.monotonic()<end)
                self.v.root.update()
                time.sleep(.002)
            require(self.v.sequence==before+1 and self.v.entry.get()=='')
            require(self.events['press']==self.events['release']==previous+1)
            return self.v.inspect()
    return DriverWithClicks(view)


def exercise(driver,path,pairs,votes):
    sequence=revision=serial=reads=0
    rows=[]
    log=[]
    counts=Counter()
    refusals=Counter()
    accepted=[]
    registered={ticket:tuple(sha(s) for s in signals) for ticket,signals in pairs}
    require(len(registered)==len(pairs)==10)
    consumed=set()
    decisions=[]
    def confirm():
        nonlocal reads
        seen=inspect_db(path)
        require(seen==((revision,serial),rows))
        reads+=1
        return seen
    def submit(item,wanted,table,click=False):
        nonlocal sequence
        sequence+=1
        driver.click_next=click
        # Store.submit and Store.undo are only reached by the original Tk callbacks.
        response=driver.submit(sequence,revision,item)
        require(response==(wanted,visible(table)))
        counts[wanted]+=1
        log.append([sequence,wanted,digest(item),digest(response)])

    def send(owner,ledger):
        nonlocal revision,serial
        result,digit=decide(owner,ledger,registered,consumed)
        if result!='ok':
            refusals[result]+=1
            return result
        start,requests=drafts(digit)
        add,query,remove=requests
        require(start not in {r[3] for r in rows})
        saved=list(rows)
        entry=('A'+str(serial+1),'alarm',None,start,None,'UTC')
        rows.append(entry)
        submit(add,'added',rows,True)
        revision+=1
        serial+=1
        confirm()
        submit(query,'listed',[entry])
        confirm()
        submit(remove,'removed',saved,True)
        revision+=1
        rows.pop()
        confirm()
        submit('undo','undone',saved+[entry])
        revision+=1
        rows.append(entry)
        confirm()
        require(driver.filter('F6')==('alarm',visible(rows)))
        counts['filter']+=1
        confirm()
        accepted.append(digit)
        return result

    def monitor():
        snapshot=confirm()
        return (driver.typed,driver.keys,dict(driver.events),driver.v.sequence,
                driver.v.port.sequence,driver.v.port.permit,snapshot)

    def refuse(owner,why,ledger=votes):
        before=monitor()
        require(send(owner,ledger)==why)
        require(monitor()==before)

    confirm()
    for i,pair in enumerate(pairs):
        refuse(None,'unbound')
        refuse(prepare(pair,'missing'),'pending')
        refuse(prepare(pair,'skew'),'skew')
        refuse(prepare(pair,'revoked'),'revoked')
        refuse(prepare(pair,'late'),'expired')
        ticket,signals=pair
        other=((ticket[0]+1,ticket[1],ticket[2]),signals)
        refuse(prepare(other,'ready'),'unregistered')
        crossed=(ticket,(signals[0],pairs[i-1][1][1],signals[2]))
        refuse(prepare(crossed,'ready'),'wrong_signal')
        refuse(prepare(pair,'ready'),'no_prediction',{})
        # Deliberately splice a fresh optical event from a different request after receipt.
        mixed=prepare(pair,'ready')
        mixed.received[1]=prepare(pairs[i-1],'ready').received[1]
        refuse(mixed,'mismatch')
        ready=prepare(pair,'ready')
        before=monitor()
        outcome=send(ready,votes)
        if outcome=='conflict':
            require(monitor()==before)
        else:
            require(outcome=='ok')
        decisions.append(dict(predictions=[votes[(m,sha(s))] for m,s in enumerate(signals)],
                              bound_sha256=digest(registered[ticket]),decision=outcome,
                              utc=None if outcome=='conflict' else f'07:{accepted[-1]:02d}'))
        refuse(ready,'closed')
        refuse(prepare(pair,'ready'),'consumed')
    require(set(registered)==consumed)
    require(len(accepted)==9 and refusals['conflict']==1)
    before_undo=digest(rows)
    while rows:
        rows.pop()
        submit('undo','undone',rows)
        revision+=1
        serial-=1
        confirm()
    require(driver.filter('F6')==('alarm',[]))
    counts['filter']+=1
    confirm()
    require(driver.events['press']==driver.events['release']==18)
    require(driver.typed==driver.events['entry_keys'])
    require(driver.keys==37 and sequence==45 and revision==36 and serial==0)
    return dict(decisions=decisions,accepted_digits=accepted,times_utc=[f'07:{i:02d}' for i in accepted],
        form_submissions=sequence,actions=dict(counts),revision=revision,sql_checks=reads,
        no_event_refusals=dict(refusals),strict_parse_pairs=3*len(accepted),
        typed_hex=driver.typed,keyboard_commands=driver.keys,clicks=driver.events['release'],
        loaded_state_sha256=before_undo,trace_sha256=digest(log),empty_and_rolled_back=True)


def isolated_child():
    work=Path.cwd().resolve()
    require(work.parent==HERE and work.name.startswith('lab-') and os.environ.get('HOME')==str(work))
    require(os.environ.get('TMPDIR')==str(work) and os.environ.get('OFFLINE_FORM')=='isolated-v1')
    auth=Path(os.environ['XAUTHORITY']).resolve()
    require(auth.parent.parent==work and auth.parent.name.startswith('xvfb-run.') and auth.is_file())
    from calendar_form.desktop import View,isolated
    from calendar_form.store import Store,Port
    isolated()
    panel,votes,evidence=java(work)
    path=work/'records.sqlite'
    store=Store(path)
    app=None
    try:
        app=View(Port(store))
        outcome=exercise(mouse_driver(app),path,bind(panel),votes)
    finally:
        if app is not None:
            app.root.destroy()
        store.close()
    require(inspect_db(path)==((36,0),[]))
    sources=['calendar_form/'+p+'.py' for p in ['contract','desktop','store']]
    sources+=['bilingual_slots/'+p for p in ['strict.py','parser.py','temporal.py','weights.py','WEIGHTS.json']]
    return dict(schema='hepta.lab.digit-alarm.v1',authority='DENY_ALL',external_actions=0,
        simulation='private Xvfb / Tk / xdotool / SQLite',device_runs=0,closed_database_reopened=True,
        sources={**PINS,**{n:sha((HERE.parent/n).read_bytes()) for n in sources}},**evidence,**outcome)


def launch():
    with tempfile.TemporaryDirectory(prefix='lab-',dir=HERE) as tmp:
        env=dict(PATH='/usr/bin:/bin',LANG='C.UTF-8',HOME=tmp,TMPDIR=tmp,
                 XDG_CONFIG_HOME=tmp,XDG_CACHE_HOME=tmp,XDG_RUNTIME_DIR=tmp,
                 OFFLINE_FORM='isolated-v1',PYTHONDONTWRITEBYTECODE='1')
        cmd=['/usr/bin/xvfb-run','-a','-s','-screen 0 1100x700x24 -nolisten tcp',
             '/usr/bin/python3','-I','-B',str(HERE/'check.py'),'--child']
        r=subprocess.run(cmd,env=env,cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                         check=True,timeout=155)
        report=json.loads(r.stdout)
        require(report['authority']=='DENY_ALL' and report['external_actions']==0)
        return report


if __name__=='__main__':
    if sys.argv[1:]==['--child']:
        sys.stdout.buffer.write(canonical(isolated_child())+b'\n')
    elif len(sys.argv)==1:
        print(json.dumps(launch(),indent=2,sort_keys=True))
    else:
        raise SystemExit('python3 -B check.py')
