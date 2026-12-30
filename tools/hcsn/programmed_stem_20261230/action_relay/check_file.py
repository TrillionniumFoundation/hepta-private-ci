"""Read only the bounded output of this private Xedit session, never a supplied path."""
import sys,os,stat
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import private,check

if __name__=="__main__":
    private()
    check(len(sys.argv)==1,"no arguments")
    fd=os.open("report.txt",os.O_RDONLY|os.O_NOFOLLOW)
    try:
        st=os.fstat(fd)
        check(stat.S_ISREG(st.st_mode) and st.st_nlink==1 and st.st_size<=64,"one small file")
        data=os.read(fd,65)
        check(len(data)==st.st_size and all(k in b"-0123456789\n" for k in data),"integer bytes")
        print(data.hex() or "empty")
    finally:
        os.close(fd)
