"""Replay the first 12 newly generated sensor sets through a second private X11 window."""
from pathlib import Path
import re
import struct
import sys
import time
import json
import numpy as np
from signals import HERE,Witness,Local,guard
from infer import digest
from window import isolated
from desktop import _owned

N=12
PLANES=('a','b','again','shiftA','shiftB','rough')


def display():
    # The process only starts under the new dedicated display set by the parent.
    import os
    room=Path.cwd()
    guard(room==Path(os.environ['HOME']) and Path(os.environ['XAUTHORITY'])==room/'authority')
    guard(re.fullmatch(':[0-9]{1,5}',os.environ['DISPLAY']) and
          (room/'session').read_text()==os.environ['DISPLAY'])
    import tkinter as tk
    root=tk.Tk()
    root.geometry('384x768+880+25')
    root.title('Synthetic sensors')
    canvas=tk.Canvas(root,width=384,height=768,bd=0,highlightthickness=0)
    canvas.pack()
    image=tk.PhotoImage(file='signal.pgm').zoom(2,2)
    canvas.create_image(0,0,image=image,anchor='nw')
    root.update()
    (room/'sensor.id').write_text(str(canvas.winfo_id()))
    root.mainloop()


def panels(win,pack):
    ui=win.ui
    room=ui.root
    contact=np.stack([pack[k][:N] for k in PLANES],axis=1).transpose(0,2,1,3).reshape(384,192)
    with (room/'signal.pgm').open('xb') as f:
        f.write(b'P5\n192 384\n255\n')
        f.write(contact.tobytes())
    code='import sys;sys.path.insert(0,'+repr(str(HERE))+');from capture import display;display()'
    with _owned([sys.executable,'-IB','-c',code],room,ui.env) as viewer:
        end=time.monotonic()+12
        while not (room/'sensor.id').is_file() and time.monotonic()<end:
            guard(viewer.poll() is None)
            time.sleep(.04)
        target=(room/'sensor.id').read_text()
        guard(re.fullmatch(r'[1-9][0-9]*',target))
        raw=ui.command('xwd','-silent','-nobdrs','-id',target)
        h=struct.unpack('>25I',raw[:100])
        guard(h[1:3]==(7,2) and h[4:6]==(384,768) and h[7]==0 and h[11]==32)
        rows=np.frombuffer(raw,'u1',h[12]*768,h[0]+12*h[19]).reshape(768,h[12])
        seen=rows[:,:384*4:4][::2,::2].copy()
    ui.x('windowfocus','--sync',win.main)
    guard(np.array_equal(seen,contact))
    blocks=seen.reshape(N,32,6,32).transpose(0,2,1,3)
    return {k:blocks[:,i].copy() for i,k in enumerate(PLANES)}


def trial(reader,ch,buffers,tags,questions):
    rows=[]
    for i in range(N):
        a,b,m,u,v,r=(buffers[k][i] for k in PLANES)
        wrong=buffers['b'][(i+1)%N]
        pasted=wrong.copy()
        pasted[:8]=b[:8]
        cases=((a,b),(a,None),(None,b),(a,wrong),(a,pasted),(u,v),(a,r))
        out=[]
        for j,(first,second) in enumerate(cases):
            value=reader.individual(first,second,int(tags[i]),str(questions[i]),1+i*len(cases)+j,ch)
            out.append(value)
        rows.append(out)
    return np.array(rows)


def main(split):
    guard(split in ('dev','held'))
    with np.load(HERE/'.scratch'/(split+'.npz'),allow_pickle=False) as z:
        observed={k:z[k][:N] for k in z.files}
    reader=Witness()
    control=Local()
    expected=trial(reader,control,observed,observed['tag'],observed['query'])
    with isolated() as win:
        seen=panels(win,observed)
        data=trial(reader,win,seen,observed['tag'],observed['query'])
        guard(np.array_equal(data,expected) and win.writes==control.writes)
        guard(not data[:,1:4,2].any())
        reads=win.writes
    np.save(HERE/'.scratch'/(split+'-ui.npy'),data,allow_pickle=False)
    return dict(split=split,rows=N,panels=N*len(PLANES),calls=N*data.shape[1],
                receipt_reads=reads,digest=digest({'result':data})['result'],
                clean_up=True,sensor_equal=True,decisions_equal=True,
                order=['normal','missing_B','missing_A','foreign_B','retag_B','shifted_both','rough_B'])


if __name__=='__main__':
    print(json.dumps(main(sys.argv[1]),sort_keys=True,indent=1))
