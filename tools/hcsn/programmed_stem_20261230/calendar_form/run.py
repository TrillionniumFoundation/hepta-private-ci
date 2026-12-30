"""Launch one disposable display. Only the private child ever imports Tk or xdotool."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from calendar_form.contract import canonical,envelope,load,require
from calendar_form.store import Port,Store
from calendar_form.verify import exercise


def worker(items):
    from calendar_form.desktop import Driver,View,isolated
    isolated()
    with tempfile.TemporaryDirectory(prefix='records-') as folder:
        path = Path(folder)/'fixture.sqlite'
        store = Store(path)
        view = None
        try:
            view = View(Port(store))
            driver = Driver(view)
            receipt = exercise(items,driver,path)
            return dict(receipt,ui='private Xvfb / Tk / xdotool',
                        typed_hex_characters=driver.typed,fixed_keys=driver.keys)
        finally:
            if view is not None:
                view.root.destroy()
            store.close()


def launch(raw):
    load(raw)
    require(all(shutil.which(c) for c in ('Xvfb','xvfb-run','xauth','xdotool')))
    with tempfile.TemporaryDirectory(prefix='calendar-test-') as folder:
        env = dict(os.environ,HOME=folder,TMPDIR=folder,OFFLINE_FORM='isolated-v1',
                   PYTHONDONTWRITEBYTECODE='1',XDG_CONFIG_HOME=folder,XDG_CACHE_HOME=folder)
        for k in ('DISPLAY','XAUTHORITY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS','PYTHONPATH'):
            env.pop(k,None)
        cmd = ['xvfb-run','-a','-s','-screen 0 1100x700x24 -nolisten tcp',
               sys.executable,'-B',str(HERE/'run.py'),'--worker']
        result = subprocess.run(cmd,env=env,cwd=folder,input=raw,stdout=subprocess.PIPE,timeout=180,check=True)
        return result.stdout


if __name__=='__main__':
    try:
        require(len(sys.argv)==2)
        if sys.argv[1]=='--worker':
            sys.stdout.buffer.write(canonical(worker(load(sys.stdin.buffer.read(65537))))+b'\n')
        else:
            with Path(sys.argv[1]).open('rb') as f:
                raw = f.read(65537)
            sys.stdout.buffer.write(launch(raw))
    except Exception as error:
        if len(sys.argv)==2 and sys.argv[1]=='--worker':
            raise
        sys.stdout.buffer.write(canonical(envelope(status='aborted',sandbox=True,error=type(error).__name__))+b'\n')
        sys.exit(1)
