"""The oracle alone can open the CSV. Never pass its rows to the editor."""
from task import *
import io,csv
def read(path):
    raw=path.read_bytes()
    pin=json.loads((HERE/'PIN.json').read_bytes())
    assert len(raw)==pin['bytes']
    assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==pin['sha']
    records={y:[] for y in YEARS}
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        def numeric(k,v):
            return row[k] not in ('NA','') and float(row[k])>=v
        bits=[numeric('bill_length_mm',44),numeric('bill_depth_mm',17),
              numeric('flipper_length_mm',200),numeric('body_mass_g',4200),
              row['sex'].lower()=='male',row['island']=='Biscoe',row['species']=='Adelie']
        records[int(row['year'])].append(sum(1<<i for i,b in enumerate(bits) if b))
    assert sum(map(len,records.values()))==344
    return records
def collect(rows,allowed):
    return {str(y):[sum(int((z&q)!=0) for z in rows[y]) for q in allowed] for y in YEARS}
def probes(path):
    rows=read(path)
    return dict(totals={str(y):len(rows[y]) for y in YEARS},
                masks=PROBES+WINDOWS,feedback=collect(rows,PROBES+WINDOWS))
def seal():
    names=['PLAN_ZH.md','PIN.json','task.py','source.py','learn.py','predict.py','score.py',
           '../stem_capacity/bank.py','../stem.py']
    return {p:digest((HERE/p).read_bytes()) for p in names}
if __name__=='__main__':
    if sys.argv[1]=='lock':save('LOCK.json',seal())
    elif sys.argv[1]=='probes':
        verify()
        save('PROBES.json',probes(Path(sys.argv[2])))
    elif sys.argv[1]=='release':
        verify()
        freeze=json.loads(Path('FREEZE.json').read_bytes())
        for p,h in freeze.items():assert digest(Path(p).read_bytes())==h
        save('TARGETS.json',collect(read(Path(sys.argv[2])),HOLD))
    else:raise ValueError()
