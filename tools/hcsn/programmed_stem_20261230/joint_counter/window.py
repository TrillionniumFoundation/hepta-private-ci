"""Spawn a fresh authenticated Xvfb. Inspect only the canvas XID provided by our own child."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import shutil
import struct
import sys
from tempfile import TemporaryDirectory
import time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'joint_desktop'))
from desktop import _environment,_display,_owned


def digit_read(buf):
    if len(buf)<100:
        raise ValueError('absent image')
    h=struct.unpack('>25I',buf[:100])
    if (h[1:3]!=(7,2) or h[4:6]!=(840,82) or h[7]!=0 or h[11]!=32 or
            h[14:17]!=(0xff0000,0xff00,0xff)):
        raise ValueError('unknown display format')
    start=h[0]+12*h[19]
    rows=h[12]
    if len(buf)<start+82*rows:
        raise ValueError('truncated display')
    # Sample actual monochrome bars. Decoder does not import Tk segment definitions.
    centers=((19,7),(32,23),(32,55),(19,70),(5,55),(5,23),(19,38))
    mapping={63:0,6:1,91:2,79:3,102:4,109:5,125:6,7:7,127:8,111:9}
    result=''
    for j in range(20):
        flags=0
        for bit,(x,y) in enumerate(centers):
            n=start+rows*y+4*(x+42*j)
            if min(buf[n:n+3])>210:
                flags|=1<<bit
        if flags not in mapping:
            raise ValueError('unreadable display')
        result+=str(mapping[flags])
    return result


class Window:
    def __init__(self,ui,canvas,main):
        self.ui,self.canvas,self.main=ui,canvas,main
        self.writes=0
        self.previous=None
        self.ui.x('windowfocus','--sync',main)

    def exchange(self,packet):
        if not re.fullmatch('[1-3][0-9]{19}',packet):
            raise ValueError('invalid control')
        self.ui.alive()
        if self.ui.x('getwindowfocus').strip()!=self.main.encode():
            raise RuntimeError('foreign focus')
        self.ui.x('type','--delay','2',packet)
        self.ui.x('key','Return')
        self.writes+=1
        until=time.monotonic()+3
        while time.monotonic()<until:
            raw=self.ui.command('xwd','-silent','-nobdrs','-id',self.canvas)
            try:
                read=digit_read(raw)
            except ValueError:
                time.sleep(.03)
                continue
            if read!=self.previous:
                self.previous=read
                return read
            time.sleep(.02)
        raise RuntimeError('no changed receipt')


@contextmanager
def isolated():
    scratch=HERE/'.scratch'
    scratch.mkdir(exist_ok=True)
    programs={name:shutil.which(name,path=os.defpath) for name in ('Xvfb','xdotool','xwd')}
    if not all(programs.values()):
        raise RuntimeError('missing private display tools')
    with TemporaryDirectory(dir=scratch) as folder:
        room=Path(folder)
        env=_environment(room)
        with _display(room,env,programs) as ui:
            (room/'session').write_text(ui.env['DISPLAY'])
            code='import sys;sys.path.insert(0,'+repr(str(HERE))+');import box;box.private_view()'
            with _owned([sys.executable,'-IB','-c',code],room,ui.env) as proc:
                ui.target=proc
                start=time.monotonic()
                while not (room/'ready').exists() and time.monotonic()-start<10:
                    ui.alive()
                    time.sleep(.05)
                ids=(room/'ready').read_text()
                if not re.fullmatch('[1-9][0-9]* [1-9][0-9]*',ids):
                    raise RuntimeError('canvas setup')
                yield Window(ui,*ids.split())
    if room.exists():
        raise RuntimeError('unclean private room')
