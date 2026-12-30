"""Second read-only process for delivery, separate from the editable Xedit inode."""
import sys,os,stat
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from isolate import private,check

if __name__=="__main__":
    private()
    check(len(sys.argv)==1,"no arguments")
    d=os.open("receipt",os.O_RDONLY|os.O_NOFOLLOW|os.O_DIRECTORY)
    try:
        try:
            fd=os.open("current.txt",os.O_RDONLY|os.O_NOFOLLOW,dir_fd=d)
        except FileNotFoundError:
            print("absent")
        else:
            try:
                st=os.fstat(fd)
                check(stat.S_ISREG(st.st_mode) and 0<st.st_size<=64,"small regular file")
                b=os.read(fd,65)
                check(len(b)==st.st_size and all(c in b"-0123456789" for c in b),"decimal")
                print(b.hex())
            finally:
                os.close(fd)
    finally:
        os.close(d)
