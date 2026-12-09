import os,shutil
from pathlib import Path
r=Path(__file__).resolve().parent;src=r/'git-meta-operator';out=src/'fit';out.mkdir(mode=0o700)
cmd=[shutil.which('bwrap'),'--die-with-parent','--unshare-all','--ro-bind','/usr','/usr','--dev','/dev','--proc','/proc','--tmpfs','/tmp','--chdir','/tmp','--clearenv','--setenv','LC_ALL','C']
for s in ('/lib','/lib64','/bin'):
 if os.path.islink(s):cmd.extend(['--symlink',os.readlink(s),s])
 elif os.path.exists(s):cmd.extend(['--ro-bind',s,s])
cmd.extend(['--ro-bind',str(src/'public'),'/input','--ro-bind',str(r/'meta_fit.py'),'/fit.py','--bind',str(out),'/output','--','/usr/bin/python3','-IS','/fit.py'])
os.execv(cmd[0],cmd)
