from pathlib import Path
import sys
p=Path(__file__).resolve().parent
s=(p/'r8.py').read_text()
s=s.split('arms=')[0]+"""arms=['response','square','aligned','label']
def sha"""+s.split('def sha',1)[1]
s=s.split('def tbl')[0]+'def centers'+s.split('def centers')[1].split('def design')[0]
s+=(p/'inverse.py').read_text().split('    for tag in (arms')[0]
s+=(p/'descent.py').read_text()
s+='\ndef run(res):'+(p/'r8.py').read_text().split('def run(res):')[1]
s=s.replace('    table,err=tbl()','    err=0.').replace('==10 for z','==17 for z').replace('r8','r19')
compile(s,'descent','exec')
Path(sys.argv[1]).write_text(s)
