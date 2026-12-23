from pathlib import Path
import sys
here=Path(__file__).resolve().parent
s=(here/'r8.py').read_text()
s=s.split('arms=')[0]+"""arms=['G15','G4','G16','Fit','Wall4','WallFit','MLP']
def sha"""+s.split('def sha',1)[1]
s=s.split('def tbl')[0]+'def centers'+s.split('def centers')[1]
s=s.split('def design')[0]+'def ridge'+s.split('def ridge')[1]
s=s.split('def trial')[0]+(here/'clock_gpu.py').read_text()+'\ndef run(res):'+s.split('def run(res):')[1]
s=s.replace('    table,err=tbl()','    err=0.').replace('==10 for z','==9 for z').replace('r8','r16')
compile(s,'clock','exec')
Path(sys.argv[1]).write_text(s)
