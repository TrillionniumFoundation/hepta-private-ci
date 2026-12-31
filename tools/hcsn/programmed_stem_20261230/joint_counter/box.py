"""A disposable virtual counter. Only decimal packets enter this UI."""
from dataclasses import dataclass,replace
import re


@dataclass(frozen=True)
class Note:
    serial:int
    context:int
    ticket:int
    kind:int
    x:int
    rate:int
    n:int
    cap:int
    amount:int

    def valid(self):
        return (1<=self.serial<=9999 and 0<=self.context<32 and self.ticket in (0,1)
                and 0<=self.kind<=3 and 0<=self.x<=9 and 1+(self.kind>=2)<=self.rate<=3
                and 2<=self.n<=6 and 1<=self.cap<=3999 and 0<=self.amount<=9999)

    def wire(self,op):
        if not self.valid() or type(op) is not int or not 1<=op<=4:
            raise ValueError('out of bounds')
        return (f'{op}{self.serial:04}{self.context:02}{self.ticket}{self.kind}{self.x}'
                f'{self.rate}{self.n}{self.cap:04}{self.amount:04}')

    @staticmethod
    def unpack(s):
        if type(s) is not str or not re.fullmatch('[1-4][0-9]{19}',s):
            raise ValueError('invalid packet')
        packet=Note(int(s[1:5]),int(s[5:7]),*map(int,s[7:12]),int(s[12:16]),int(s[16:]))
        if packet.wire(int(s[0]))!=s:
            raise ValueError('bad format')
        return int(s[0]),packet


def iterative(note):
    # Independent of the solver, its bitstream, the recognition output score and the scorer.
    end=subtotal=note.x
    for _ in range(1,note.n):
        end=(end+note.rate) if note.kind<2 else (end*note.rate)
        subtotal+=end
    return (end,subtotal)[note.kind in (0,2)]


class Counter:
    def __init__(self):
        self.saved={}

    def receive(self,request):
        op,p=Note.unpack(request)
        state,old=self.saved.get(p.serial,(0,None))
        if op==1 and not state:
            actual=replace(p,amount=iterative(p))
            state=1 if 1<=actual.amount<=actual.cap and actual==p else 4
            self.saved[p.serial]=(state,actual)
        elif op==2 and state==1 and old==p:
            state,actual=2,old
            self.saved[p.serial]=(state,actual)
        elif op==3 and state in (1,2,3) and old.serial==p.serial:
            state,actual=3,old
            self.saved[p.serial]=(state,actual)
        else:
            state,actual=4,old or p
        return actual.wire(state)


def private_view():
    # Only an internal child invoked by window.py can reach this path.
    import os
    from pathlib import Path
    launch=Path('session')
    if (Path.cwd()!=Path(os.environ.get('HOME','')) or
        not re.fullmatch(':[0-9]{1,5}',os.environ.get('DISPLAY','')) or
        Path(os.environ.get('XAUTHORITY',''))!=Path.cwd()/'authority' or
        not launch.is_file() or launch.read_text()!=os.environ.get('DISPLAY')):
        raise RuntimeError('no isolated session')
    import tkinter as tk
    root=tk.Tk()
    root.title('Local simulation')
    root.geometry('864x276+30+30')
    root.resizable(False,False)
    root.configure(bg='#10212c')
    tk.Label(root,text='VIRTUAL SUPPLY DESK    /    LOCAL ONLY',fg='#affece',bg='#10212c',
             font=('DejaVu Sans',15,'bold')).pack(pady=13)
    canvas=tk.Canvas(root,width=840,height=82,bg='#10212c',bd=0,highlightthickness=0)
    canvas.pack()
    state=tk.Label(root,text='Ready',fg='#e7f6fc',bg='#10212c',font=('DejaVu Sans',16))
    state.pack(pady=9)
    tk.Label(root,text='Status   /   Reference   /   Route   /   Rule   /   Entry   /   Cap   /   Value',
             fg='#9eb5c0',bg='#10212c',font=('DejaVu Sans',11)).pack()
    symbols=('abcdef','bc','abdeg','abcdg','bcfg','acdfg','acdefg','abc','abcdefg','abcdfg')
    bars=[(8,5,30,10),(30,10,35,36),(30,42,35,68),(8,68,30,73),
          (3,42,8,68),(3,10,8,36),(8,36,30,42)]
    def show(note):
        canvas.delete('all')
        for j,d in enumerate(note):
            for r in symbols[int(d)]:
                x,y,a,b=bars[ord(r)-97]
                canvas.create_rectangle(x+42*j,y,a+42*j,b,outline='',fill='#f6ffff')
        state.configure(text=['Ready','Pending review','Reserved locally','Withdrawn','Declined'][int(note[0])])
    counter=Counter()
    buf=''
    def key(event):
        nonlocal buf
        if event.keysym=='Return':
            try:
                show(counter.receive(buf))
            except ValueError:
                show('0'*20)
            buf=''
        elif event.keysym=='Escape':
            buf=''
        elif event.char in '0123456789' and len(buf)<21:
            buf+=event.char
    root.bind('<KeyPress>',key)
    root.update()
    root.focus_force()
    canvas.update()
    Path('ready').write_text(str(canvas.winfo_id())+' '+str(root.winfo_id()))
    root.mainloop()
