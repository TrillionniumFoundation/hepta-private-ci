"""Freeze disjoint row quartets and exact truth before any model inference."""
from pathlib import Path
import csv,hashlib,json,sqlite3
ROOT=Path(__file__).resolve().parent
FIELDS=['bill_length_mm','bill_depth_mm','flipper_length_mm','body_mass_g']
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def dump(name,x):(ROOT/name).write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def database(dest):
 db=sqlite3.connect(dest);db.execute("CREATE TABLE observations (rid INTEGER PRIMARY KEY,species TEXT,island TEXT,bill_length_mm REAL,bill_depth_mm REAL,flipper_length_mm INTEGER,body_mass_g INTEGER,sex TEXT,year INTEGER)")
 with (ROOT/'source/penguins.csv').open() as f:
  for rid,r in enumerate(csv.DictReader(f),1):
   db.execute("INSERT INTO observations VALUES(?,?,?,?,?,?,?,?,?)",(rid,r['species'],r['island'],*[float(r[k]) if r[k]!='NA' else None for k in FIELDS],r['sex'],int(r['year'])))
 db.commit();return db
def frozen():
 db=database(':memory:');rows=[r[0] for r in db.execute("SELECT rid FROM observations WHERE "+" AND ".join(f+" IS NOT NULL" for f in FIELDS))]
 rows.sort(key=lambda i:digest(f"hepta-real-table-v1-20261209/row/{i}"));assert len(rows)>=320
 tasks=[];labels={}
 for i in range(80):
  key=f"penguin-q{i:03d}";ids=rows[4*i:4*i+4];field=FIELDS[(i//2)%4];direction=['largest','smallest'][i%2]
  choices=sorted(ids,key=lambda q:digest(f'{key}/option/{q}'))
  coverage=[4,3,2,4][((i//8)+(i%8))%4]
  visible=sorted(sorted(ids,key=lambda q:digest(f'{key}/initial/{q}'))[:coverage])
  split='train' if i<32 else 'validation' if i<48 else 'test'
  sql_dir='DESC' if direction=='largest' else 'ASC'
  true_rid=db.execute(f"SELECT rid FROM observations WHERE rid IN (?,?,?,?) ORDER BY {field} {sql_dir},rid ASC LIMIT 1",ids).fetchone()[0]
  labels[key]={'answer':'ABCD'[choices.index(true_rid)],'rid':true_rid}
  tasks.append(dict(id=key,split=split,rows=sorted(ids),options=choices,field=field,direction=direction,visible=visible))
 assert len({rid for t in tasks for rid in t['rows']})==320
 dump('tasks.json',tasks);dump('score_only.json',labels)
if __name__=='__main__':frozen()
