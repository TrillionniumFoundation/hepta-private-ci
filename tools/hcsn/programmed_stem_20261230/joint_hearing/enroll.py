"""Build the reversible acoustic overlay once, entirely from separate isolated words."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from acoustic import Hearing
from image import restore
from source import enrollment

if __name__=='__main__':
    _,old,labels=restore(sys.argv[1])
    packet=Hearing(old,labels,enrollment()).pack()
    sys.stdout.buffer.write(packet)
