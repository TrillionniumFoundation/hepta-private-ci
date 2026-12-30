"""Use a new headless Calc instance on a private random local pipe, no user profile."""
from contextlib import contextmanager
from pathlib import Path
import os,secrets,subprocess,time
import uno
from com.sun.star.beans import PropertyValue


def require(ok,reason):
    if not ok:raise ValueError(reason)


def options(**pairs):
    return tuple(PropertyValue(k,0,v,0) for k,v in pairs.items())


@contextmanager
def private(root):
    path=str(root)
    env=dict(HOME=path,TMPDIR=path,XDG_CONFIG_HOME=path,XDG_CACHE_HOME=path,
             XDG_DATA_HOME=path,XDG_RUNTIME_DIR=path,SAL_USE_VCLPLUGIN="svp",
             PATH="/usr/bin:/bin",LANG="C.UTF-8")
    name="heptademo"+secrets.token_hex(16)
    endpoint="pipe,name="+name+";urp;"
    args=["/usr/bin/soffice","-env:UserInstallation="+(root/"profile").as_uri(),
          "--headless","--norestore","--nodefault","--nologo","--nofirststartwizard",
          "--accept="+endpoint+"StarOffice.ComponentContext"]
    ctx=uno.getComponentContext()
    resolver=ctx.ServiceManager.createInstanceWithContext("com.sun.star.bridge.UnoUrlResolver",ctx)
    proc=subprocess.Popen(args,cwd=root,env=env,start_new_session=True,stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    desktop=None
    try:
        for i in range(150):
            require(proc.poll() is None,"private office exited")
            try:
                target=resolver.resolve("uno:"+endpoint+"StarOffice.ComponentContext")
                break
            except Exception:time.sleep(.1)
        else:raise RuntimeError("no private Calc pipe")
        desktop=target.ServiceManager.createInstanceWithContext("com.sun.star.frame.Desktop",target)
        yield desktop
    finally:
        if desktop is not None:
            try:desktop.terminate()
            except Exception:pass
        try:proc.wait(timeout=10 if desktop else 1)
        except subprocess.TimeoutExpired:
            # Start was in a private session. No global process or existing desktop is selected.
            import signal
            if proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
            proc.wait(timeout=10)


@contextmanager
def document(app,path=None):
    if path is not None:
        require(path.parent==Path.cwd() and path.suffix==".ods","document boundary")
    doc=app.loadComponentFromURL("private:factory/scalc" if path is None else path.as_uri(),
          "_blank",0,options(Hidden=True,MacroExecutionMode=0,UpdateDocMode=0))
    require(doc is not None,"document")
    try:yield doc
    finally:doc.close(True)


def save(doc,path):
    require(path.parent==Path.cwd() and path.suffix==".ods" and not path.exists(),"document boundary")
    doc.calculateAll()
    doc.storeAsURL(path.as_uri(),options(FilterName="calc8",Overwrite=False))
