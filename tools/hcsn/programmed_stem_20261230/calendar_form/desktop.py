"""Independent Tk display controls. The host injects only hex frames and fixed keys."""
import json
import os
import re
import subprocess
import time
import tkinter as tk
from .contract import require


def isolated():
    require(re.fullmatch(r':[0-9]+(?:\.0)?',os.environ.get('DISPLAY','')) and
            'xvfb-run' in os.environ.get('XAUTHORITY','') and os.environ.get('OFFLINE_FORM')=='isolated-v1')


class View:
    def __init__(self,port):
        isolated()
        self.port = port
        self.root = root = tk.Tk()
        root.title('Hepta | Offline alarm and calendar records')
        root.geometry('1040x620')
        root.configure(bg='#f4f6fa')
        self.sequence = 0
        self.fail = False
        def problem(*unused):
            self.fail = True
        root.report_callback_exception = problem
        tk.Label(root,text='Offline calendar and alarms',font=('TkDefaultFont',19,'bold'),
                 bg='#f4f6fa',fg='#112238').pack(anchor='w',padx=24,pady=(18,4))
        tk.Label(root,text='Private test records only. No notifications or external calendar access.',
                 bg='#f4f6fa',fg='#4b6073').pack(anchor='w',padx=24)
        self.entry = tk.Entry(root,font=('TkFixedFont',10),exportselection=False)
        self.entry.pack(fill='x',padx=24,pady=16)
        bar = tk.Frame(root,bg='#f4f6fa')
        bar.pack(fill='x',padx=24)
        tk.Button(bar,text='Submit (Enter)',command=self.submit).pack(side='left',padx=2)
        for key,kind in (('F5','all'),('F6','alarm'),('F7','calendar')):
            tk.Button(bar,text=f'{kind.title()} ({key})',
                      command=lambda k=kind:self.display(k)).pack(side='left',padx=2)
            root.bind('<'+key+'>',lambda _,k=kind:self.display(k))
        self.label = tk.Label(root,bg='#f4f6fa',fg='#005d50',font=('TkFixedFont',11))
        self.label.pack(anchor='w',padx=24,pady=12)
        self.table = tk.Listbox(root,font=('TkFixedFont',10),activestyle='none',exportselection=False)
        scroll = tk.Scrollbar(root,orient=tk.HORIZONTAL,command=self.table.xview)
        self.table.configure(xscrollcommand=scroll.set)
        self.table.pack(fill='both',expand=True,padx=24)
        scroll.pack(fill='x',padx=24,pady=(0,18))
        self.entry.bind('<Return>',lambda _:self.submit())
        self.display('all')
        root.update()
        self.entry.focus_force()
        root.update()
        require(root.focus_get()==self.entry)

    def show(self,status,rows):
        self.sequence+=1
        self.label.config(text=f'{self.sequence} | {status} | {len(rows)}')
        self.table.delete(0,'end')
        for row in rows:
            self.table.insert('end',json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(',',':')))
        self.entry.focus_force()
        return 'break'

    def display(self,kind):
        rows = self.port.store.current()
        return self.show(kind,[row for row in rows if kind=='all' or row['object']==kind])

    def submit(self):
        value = self.entry.get()
        self.entry.delete(0,'end')
        status,rows = self.port.accept(value)
        return self.show(status,rows)

    def inspect(self):
        seq,status,n = self.label.cget('text').split(' | ')
        rows = [json.loads(s) for s in self.table.get(0,'end')]
        require(len(rows)==int(n) and int(seq)==self.sequence and not self.fail)
        return status,rows


class Driver:
    def __init__(self,view):
        self.v = view
        self.last = ''
        self.typed,self.keys = 0,0

    def _send(self,*args):
        isolated()
        v = self.v
        v.root.update()
        require(v.root.focus_get()==v.entry and not v.fail)
        p = subprocess.Popen(['xdotool',*args],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            limit = time.monotonic()+12
            while p.poll() is None:
                require(time.monotonic()<limit)
                v.root.update()
                time.sleep(.002)
            require(p.returncode==0)
            v.root.update()
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()

    def _key(self,key):
        require(key in ('Return','F5','F6','F7'))
        before = self.v.sequence
        self._send('key','--clearmodifiers',key)
        self.keys+=1
        limit = time.monotonic()+2
        while self.v.sequence==before:
            require(time.monotonic()<limit)
            self.v.root.update()
            time.sleep(.002)
        require(self.v.sequence==before+1 and self.v.entry.get()=='')
        return self.v.inspect()

    def _enter(self,value):
        require(re.fullmatch('[0-9a-f]+',value) and not self.v.entry.get())
        self._send('type','--clearmodifiers','--delay','1',value)
        self.typed+=len(value)
        deadline = time.monotonic()+2
        while len(self.v.entry.get())<len(value):
            require(time.monotonic()<deadline)
            self.v.root.update()
            time.sleep(.002)
        require(self.v.entry.get()==value)
        return self._key('Return')

    def submit(self,seq,rev,item,truncate=False,lose_ack=False):
        value = self.v.port.authorize(seq,rev,item)
        self.last = value
        result = self._enter(value[:-1] if truncate else value)
        return None if lose_ack else result

    def replay(self):
        return self._enter(self.last)

    def filter(self,key):
        return self._key(key)
