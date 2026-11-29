import hashlib,json,os,pathlib,stat,sys
for pin in json.loads(sys.argv[1]):
 p=pathlib.Path(pin["path"]); st=p.lstat(); assert stat.S_ISREG(st.st_mode) and st.st_nlink==1 and p.resolve(strict=True)==p
 with p.open("rb") as f: assert hashlib.file_digest(f,"sha256").hexdigest()==pin["sha256"],str(p)
args=json.loads(sys.argv[2]); assert args[0:2]==["-I","-B"] and args[3]=="run" and args[4]=="--plan" and len(args)==6
os.execv("/usr/bin/python3.14",["/usr/bin/python3.14"]+args)
