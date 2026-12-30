"""Adapter of our old API 35 controls. The unmodified parent supplies the view tree and gates."""
from contextlib import contextmanager
from pathlib import Path
import tempfile,os,sys,subprocess
from origin import HERE,ensure,pack,fingerprint
PARENT=HERE.parent/"action_receipt"
sys.path.insert(0,str(PARENT))
from flow import locked as dependencies,compile_native,Reader,W,prepare,review
BASE=HERE.parent/"action_mobile_state"


def adapt(root):
    activity=(BASE/"StateActivity.java").read_text()
    test=(BASE/"StateTest.java").read_text()
    # Supply all eight display summaries in each setup, without any selected index or target.
    fragment="        batch=Integer.parseInt(fields[1]);"
    ensure(activity.count(fragment)==1)
    activity=activity.replace(fragment,fragment+"""
        if(fields.length!=10||batch!=0)throw new IllegalArgumentException();
        for(int j=0;j<8;j++){
            int n=Integer.parseInt(fields[j+2]);
            if(n<1||n>127)throw new IllegalArgumentException();
            SECONDS[j]=n;
            BARS[j]=n;
            END[j]=START[j]+n;
        }""")
    check="[a-z_]{2,24} [0-2]"
    ensure(test.count(check)==1)
    test=test.replace(check,"(stable|move|late|wrong_listener) 0( [0-9]{1,3}){8}")
    (root/"StateActivity.java").write_text(activity)
    (root/"StateTest.java").write_text(test)
    return fingerprint(pack([activity,test]))


@contextmanager
def android(files):
    with tempfile.TemporaryDirectory() as d:
        home=Path(d)
        tag=adapt(home)
        (home/"classes").mkdir()
        env=dict(PATH=os.environ["PATH"],HOME=d,TMPDIR=d,LANG="C.UTF-8")
        cp=os.pathsep.join(str(x) for x in files)
        java=["java","-Xmx1152m","-Djava.awt.headless=true","-Duser.home="+d,"-Djava.io.tmpdir="+d]
        build=java+[str(BASE.parent/"action_mobile_read"/"Compile.java"),"-proc:none","-classpath",cp,
                    "-d","classes","StateActivity.java","StateTest.java"]
        subprocess.run(build,check=True,cwd=home,env=env,timeout=120)
        cmd=java+["-Drobolectric.offline=true","-Drobolectric.dependency.dir="+str(files[0].parent),
                  "-cp","classes"+os.pathsep+cp,"org.junit.runner.JUnitCore","lab.crosscheck.StateTest"]
        with subprocess.Popen(cmd,cwd=home,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              text=True,encoding="utf8") as p:
            def exchange(command):
                if command is not None:
                    p.stdin.write(command+"\n")
                    p.stdin.flush()
                messages=[]
                while True:
                    msg=p.stdout.readline()
                    if not msg:raise RuntimeError("activity stopped: "+" ".join(messages)[:650])
                    if "@VIEW " in msg:return msg.split("@VIEW ",1)[1].strip()
                    messages.append(msg.strip())
            try:
                ensure(exchange(None)=="READY")
                yield exchange,tag
                tail,_=p.communicate("EXIT\n",timeout=30)
                ensure(p.returncode==0 and "OK (1 test)" in tail)
            finally:
                if p.poll() is None:p.kill()


def observe(cmd,native,arm,task,mode,values,event):
    ensure(task.read and len(values)==8)
    controls=Reader(arm,native)
    initial=cmd(mode+" 0 "+" ".join(map(str,values)))
    views=[initial]
    def request(s):
        ensure(s=="READ" or (len(s)<=7 and len(s.split())==2 and all(v.isdecimal() for v in s.split())))
        views.append(cmd(s))
        return views[-1]
    q=f"Open {task.tab.lower()} and read {task.title} in seconds"
    value,why=controls.run(q,initial,request)
    ensure(cmd("END")=="RESET "+str(len(controls.hops)))
    return dict(value=value,event=event,why=why,trace=fingerprint(pack(views)),
                hops=controls.hops,calls=controls.calls,channels=controls.panels)
