"""Synthetic integer formulas in a disposable X server. No existing display is used."""
from contextlib import contextmanager
from hashlib import sha256
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import time

_DIGITS=re.compile(r'(?:0|[1-9][0-9]{0,3})')
_PROGRAMS=('Xvfb','xdotool','xclip','libreoffice','xedit')
_PROFILE="""<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry">
<item oor:path="/org.openoffice.Office.Common/Misc">
<prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop>
<prop oor:name="FirstRun" oor:op="fuse"><value>false</value></prop>
</item>
<item oor:path="/org.openoffice.Setup/L10N">
<prop oor:name="ooLocale" oor:op="fuse"><value>en-US</value></prop>
</item>
</oor:items>
"""


class _Stop(Exception):
    pass


def _check(test,code):
    if not test:
        raise _Stop(code)


def _validate(cases):
    _check(type(cases) is list and 1<=len(cases)<=64,'case_count')
    clean=[]
    for item in cases:
        _check(type(item) is list and len(item)==4 and all(type(x) is str for x in item),'case_shape')
        a,op,b,expected=item
        _check(op in ('+','-','*','/') and all(_DIGITS.fullmatch(x) for x in (a,b,expected)),'case_tokens')
        x,y=int(a),int(b)
        valid=((op=='+' and x+y<10000) or (op=='-' and x>=y) or
               (op=='*' and x*y<10000) or (op=='/' and y!=0 and x%y==0))
        _check(valid,'case_domain')
        # No expected answer is fed to Calc. Wrong expected values stay visible.
        clean.append(('='+a+op+b,expected))
    return tuple(clean)


def _authority():
    # Xauthority record: FamilyWild, empty address/display number. Private file
    # for this server and this process tree only, with a new 128-bit cookie.
    parts=(b'',b'',b'MIT-MAGIC-COOKIE-1',secrets.token_bytes(16))
    return struct.pack('>H',65535)+b''.join(struct.pack('>H',len(x))+x for x in parts)


def _environment(root):
    env=dict(PATH=os.defpath,LANG='C.UTF-8',LC_ALL='C.UTF-8',LANGUAGE='en_US:en',TZ='UTC',
             HOME=str(root),XAUTHORITY=str(root/'authority'),NO_AT_BRIDGE='1',
             GDK_BACKEND='x11',SAL_USE_VCLPLUGIN='gen',SAL_DISABLE_OPENCL='1',
             SAL_DISABLE_OPENGL='1',SAL_DISABLE_SKIA='1',LIBGL_ALWAYS_SOFTWARE='1',
             OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',GIO_USE_VFS='local',
             DBUS_SESSION_BUS_ADDRESS='unix:path='+str(root/'no-bus'))
    for name in ('TMPDIR','XDG_RUNTIME_DIR','XDG_CACHE_HOME','XDG_CONFIG_HOME',
                 'XDG_DATA_HOME','XDG_STATE_HOME'):
        p=root/name.lower()
        p.mkdir(mode=0o700)
        env[name]=str(p)
    auth=Path(env['XAUTHORITY'])
    auth.touch(mode=0o600,exist_ok=False)
    auth.write_bytes(_authority())
    profile=root/'profile'/'user'
    profile.mkdir(parents=True,mode=0o700)
    (profile/'registrymodifications.xcu').write_text(_PROFILE,encoding='utf8')
    return env


@contextmanager
def _owned(command,root,env,pipe=False,fds=()):
    # Only programs we started in fresh process groups can receive shutdown.
    null=subprocess.DEVNULL
    proc=subprocess.Popen(command,env=env,cwd=root,stdin=subprocess.PIPE if pipe else null,
                          stdout=null,stderr=null,start_new_session=True,pass_fds=fds)
    try:
        yield proc
    finally:
        if proc.stdin and not proc.stdin.closed:
            proc.stdin.close()
        for sig in (signal.SIGTERM,signal.SIGKILL):
            if proc.poll() is not None:
                break
            try:
                if os.getpgid(proc.pid)==proc.pid:
                    os.killpg(proc.pid,sig)
                proc.wait(timeout=2)
            except ProcessLookupError:
                break
            except subprocess.TimeoutExpired:
                continue
        proc.wait(timeout=2)


@contextmanager
def _display(root,env,programs):
    # The server selects and locks an unused local socket before writing the
    # number. Do not guess a display or fall back to any inherited environment.
    rd,wr=os.pipe()
    try:
        cmd=[programs['Xvfb'],'-displayfd',str(wr),'-screen','0','1280x900x24',
             '-nolisten','tcp','-noreset','-auth',env['XAUTHORITY']]
        with _owned(cmd,root,env,fds=(wr,)) as server:
            os.close(wr)
            wr=None
            _check(select.select([rd],[],[],12)[0],'server_timeout')
            raw=os.read(rd,64)
            _check(server.poll() is None and re.fullmatch(rb'[0-9]{1,5}\n',raw),'server_start')
            display=':'+raw.strip().decode('ascii')
            yield _UI(root,dict(env,DISPLAY=display),programs,server)
    finally:
        os.close(rd)
        if wr is not None:
            os.close(wr)


def _single(raw):
    # Accept one plain decimal integer, no formula, guessing or rounding.
    field=raw.strip(b' \t\r\n')
    if re.fullmatch(rb'(?:0|[1-9][0-9]{0,3})',field):
        return field.decode('ascii')


def _lines(raw):
    if not 1<=len(raw)<=384:
        return []
    try:
        text=raw.decode('ascii').replace('\r\n','\n').removesuffix('\n')
    except UnicodeError:
        return []
    items=text.split('\n')
    return items if all(_DIGITS.fullmatch(x) for x in items) else []


class _UI:
    def __init__(self,root,env,programs,server):
        self.root,self.env,self.bin,self.server=root,env,programs,server
        self.target=None

    def alive(self):
        _check(self.server.poll() is None,'server_stopped')
        if self.target is not None:
            _check(self.target.poll() is None,'application_stopped')

    def command(self,exe,*args,optional=False,timeout=5):
        self.alive()
        result=subprocess.run([self.bin[exe],*args],env=self.env,cwd=self.root,
                              stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,timeout=timeout)
        if optional and result.returncode:
            return b''
        _check(result.returncode==0,'command_'+exe)
        return result.stdout

    def x(self,*args,**kw):
        return self.command('xdotool',*args,**kw)

    def key(self,*keys):
        self.x('key','--clearmodifiers','--delay','25',*keys)

    def text(self,value):
        self.x('type','--clearmodifiers','--delay','22',value)

    def window(self,patterns,timeout):
        until=time.monotonic()+timeout
        while time.monotonic()<until:
            for kind,pattern in patterns:
                raw=self.x('search','--onlyvisible',kind,pattern,optional=True)
                for line in raw.splitlines():
                    if re.fullmatch(rb'[1-9][0-9]*',line):
                        win=line.decode('ascii')
                        geom=self.x('getwindowgeometry','--shell',win,optional=True)
                        size=dict(re.findall(rb'^(WIDTH|HEIGHT)=([0-9]+)$',geom,re.M))
                        w,h=(int(size.get(k,b'0')) for k in (b'WIDTH',b'HEIGHT'))
                        if w>=450 and h>=250:
                            self.x('windowraise',win,'windowfocus','--sync',win)
                            return win,w,h
            time.sleep(.12)
        raise _Stop('window_timeout')

    def clip(self,optional=True):
        return self.command('xclip','-selection','clipboard','-out',optional=optional,timeout=3)

    def copy_cell(self):
        # Establish and observe a non-numeric clipboard owner before requesting
        # Ctrl+C. Stale clipboard data must not masquerade as a fresh result.
        marker=b'empty-'+secrets.token_hex(8).encode()
        with _owned([self.bin['xclip'],'-selection','clipboard','-in','-quiet'],
                    self.root,self.env,pipe=True) as clip:
            clip.stdin.write(marker)
            clip.stdin.close()
            for _ in range(30):
                time.sleep(.03)
                if self.clip()==marker:
                    break
            else:
                raise _Stop('clipboard_reset')
            self.key('ctrl+c')
            other=False
            for attempt in range(30):
                time.sleep(.055)
                raw=self.clip()
                if raw and raw!=marker:
                    other=True
                    value=_single(raw)
                    if value is not None:
                        return value
                if attempt==11:
                    self.key('ctrl+c')
            raise _Stop('clipboard_format' if other else 'clipboard_missing')

    def calc(self,formulas,out):
        self.alive()
        profile=(self.root/'profile').as_uri()
        cmd=[self.bin['libreoffice'],'-env:UserInstallation='+profile,'--nologo',
             '--norestore','--nofirststartwizard','--calc']
        with _owned(cmd,self.root,self.env) as proc:
            self.target=proc
            win,_,_=self.window((('--name','Calc'),('--class','libreoffice-calc')),35)
            time.sleep(.65)
            self.key('Escape','Escape')
            self.x('windowfocus','--sync',win)
            for i,formula in enumerate(formulas):
                # A different, initially blank cell for every independent trial.
                def position():
                    self.key('ctrl+Home')
                    if i:
                        self.x('key','--repeat',str(i),'--repeat-delay','10','Down')
                position()
                self.text(formula)
                self.key('Return')
                time.sleep(.11)
                position()
                out.append(self.copy_cell())
                self.key('Escape')
        self.target=None

    def edit(self,expected):
        self.alive()
        path=self.root/'numbers.txt'
        path.touch(mode=0o600,exist_ok=False)
        cmd=[self.bin['xedit'],'-geometry','880x640+20+20','-xrm','*Command.width: 88',
             '-xrm','*Command.height: 26',str(path)]
        with _owned(cmd,self.root,self.env) as proc:
            self.target=proc
            win,w,h=self.window((('--class','[Xx]edit'),('--name','[Xx]edit')),10)
            self.x('mousemove','--window',win,str(w//2),str(h*2//3),'click','1')
            for number in expected:
                self.text(number)
                self.key('Return')
            # Standard Athena toolbar: Quit, Save, Load. Prefer the geometry
            # requested above. Check actual file content after each attempt.
            for how in ('sized_button','key','default_button'):
                if how=='key':
                    self.key('ctrl+x','ctrl+s')
                else:
                    x='135' if how=='sized_button' else '62'
                    self.x('mousemove','--window',win,x,'13','click','1')
                for _ in range(12):
                    time.sleep(.05)
                    raw=path.read_bytes()
                    if raw:
                        time.sleep(.06)
                        return path.read_bytes(),how
            raise _Stop('editor_file_empty')


def run(cases):
    """Return a JSON-serializable measurement for 1..64 synthetic cases."""
    report=dict(schema='joint_desktop.1',ok=False,stage='validate',error=None,
                private_display=False,calc_results=[],calc_matches=0,xedit_results=[],
                xedit_matches=0,xedit_save=None,xedit_digest=None,cleanup=False)
    try:
        clean=_validate(cases)
        report['count']=len(clean)
        expected=[x[1] for x in clean]
        report['stage']='programs'
        programs={k:shutil.which(k,path=os.defpath) for k in _PROGRAMS}
        for name,path in programs.items():
            _check(path is not None,'missing_'+name)
        report['stage']='isolate'
        with tempfile.TemporaryDirectory(prefix='joint-x-') as tmp:
            root=Path(tmp).resolve()
            env=_environment(root)
            with _display(root,env,programs) as ui:
                report['private_display']=True
                report['stage']='calc'
                ui.calc([x[0] for x in clean],report['calc_results'])
                report['calc_matches']=sum(x==y for x,y in zip(report['calc_results'],expected))
                report['stage']='xedit'
                raw,method=ui.edit(expected)
                report['xedit_save']=method
                report['xedit_digest']=sha256(raw).hexdigest()
                report['xedit_results']=_lines(raw)
                report['xedit_matches']=sum(x==y for x,y in zip(report['xedit_results'],expected))
            report['stage']='cleanup'
        report['cleanup']=not root.exists()
        report['stage']='compare'
        _check(report['calc_results']==expected,'calc_mismatch')
        _check(report['xedit_results']==expected,'xedit_mismatch')
        _check(report['cleanup'],'cleanup')
        report.update(stage='complete',ok=True)
    except _Stop as err:
        report['error']=str(err)
    except subprocess.TimeoutExpired:
        report['error']='process_timeout'
    except (OSError,subprocess.SubprocessError) as err:
        report['error']=type(err).__name__
    if 'root' in locals():
        report['cleanup']=not root.exists()
    return report
