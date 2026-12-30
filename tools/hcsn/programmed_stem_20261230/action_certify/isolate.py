"""Single-use isolated display. The caller cannot supply commands, displays or arguments."""
from pathlib import Path
import contextlib,os,re,subprocess,sys,tempfile,time,json,hashlib
HERE=Path(__file__).resolve().parent
BINARY="/usr/bin/xcalc"


def check(ok,why):
    if not ok:
        raise ValueError(why)


def quiet(args,limit=4):
    return subprocess.run(args,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE,timeout=limit,check=True).stdout


def private():
    here=Path.cwd().resolve()
    check(here.parent==HERE and here.name.startswith("live-"),"fresh workspace")
    for k in ("HOME","TMPDIR","XDG_CONFIG_HOME","XDG_CACHE_HOME","XDG_RUNTIME_DIR"):
        check(os.environ.get(k)==str(here),"environment")
    check(os.environ.get("LIVE_XCALC")=="lab-only-v1","launcher")
    d=os.environ.get("DISPLAY","")
    check(re.fullmatch(r":[0-9]+",d) and int(d[1:])>=99,"private display")
    file=Path(os.environ.get("XAUTHORITY","")).resolve()
    check(file.is_file() and file.parent.name.startswith("xvfb-run.") and file.parent.parent==here,"access")
    check("WAYLAND_DISPLAY" not in os.environ and "DBUS_SESSION_BUS_ADDRESS" not in os.environ,"no user session")


def tree():
    private()
    return quiet(["/usr/bin/xwininfo","-root","-tree"]).decode("utf-8","replace")


@contextlib.contextmanager
def application(profile):
    # Both arms of each binding are fixed locally. Only the isolated harness can
    # switch them using a modifier on this Xvfb instance.
    check(profile in ("+-*","+*-","-+*","-*+","*+-","*-+"),"finite profiles")
    names={"+":"add()","-":"subtract()","*":"multiply()"}
    extra=[]
    for i,op,actual in zip((50,45,40),"+-*",profile):
        resource=(f"XCalc*ti.button{i}.translations: #override"
                  f" Shift<Btn1Down>,Shift<Btn1Up>:{names[actual]}unset()\\n"
                  f"~Shift<Btn1Down>,~Shift<Btn1Up>:{names[op]}unset()")
        extra+=["-xrm",resource]
    private()
    check("xcalc" not in tree().lower(),"already running")
    proc=subprocess.Popen([BINARY,"-geometry","+40+50",*extra],
                         stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            check(proc.poll() is None,"calculator closed")
            screen=tree()
            if "xcalc" in screen.lower() and screen.count("(has no name)")>=55:
                break
            time.sleep(.025)
        check("xcalc" in screen.lower(),"missing calculator")
        time.sleep(.06)
        yield proc
    finally:
        if proc.poll() is None:
            proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=2)


def launch(mode):
    check(mode in ("study","probe"),"fixed experiment only")
    with tempfile.TemporaryDirectory(prefix="live-",dir=HERE) as tmp:
        env=dict(PATH="/usr/bin:/bin",LANG="C.UTF-8",HOME=tmp,TMPDIR=tmp,
                 XDG_CONFIG_HOME=tmp,XDG_CACHE_HOME=tmp,XDG_RUNTIME_DIR=tmp,XDG_DATA_HOME=tmp,
                 LIVE_XCALC="lab-only-v1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
        cmd=["/usr/bin/xvfb-run","-a","-s","-screen 0 960x760x24 -nolisten tcp",
             "/usr/bin/python3","-I","-B",str(HERE/"isolate.py"),mode]
        r=subprocess.run(cmd,env=env,cwd=tmp,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE,timeout=360)
        if r.returncode!=0:
            raise RuntimeError(r.stderr.decode("utf-8","replace")[-1050:])
        return json.loads(r.stdout)


if __name__=="__main__":
    private()
    sys.path[:0]=[str(HERE),str(HERE.parent/"action_live"),str(HERE.parent/"action_verify")]
    if sys.argv[1:]==["probe"]:
        from driver import probe
        print(json.dumps(probe()))
    elif sys.argv[1:]==["study"]:
        from driver import study
        print(json.dumps(study()))
    else:
        raise SystemExit("isolated worker only")
