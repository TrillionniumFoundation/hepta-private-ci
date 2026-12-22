from pathlib import Path
import sys
p=Path(__file__).resolve().parent
s=(p/'r8.py').read_text()
s=s.split('arms=')[0]+"""arms=['global','local','globalWeighted','localWeighted']
def sha"""+s.split('def sha',1)[1]
s=s.split('def tbl')[0]+'def centers'+s.split('def centers')[1].split('def design')[0]
s+=(p/'inverse.py').read_text()
s+='\ndef run(res):'+(p/'r8.py').read_text().split('def run(res):')[1]
s=s.replace('    table,err=tbl()','    err=0.').replace('==10 for z','==13 for z').replace('r8','r18')
compile(s,'inverse','exec')
Path(sys.argv[1]).write_text(s)
