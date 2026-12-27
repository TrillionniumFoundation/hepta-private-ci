"""Preserve an interrupted attempt. No reconstruction of missing terminal confirmations."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from struct import pack
import sys

from deferred_check import HERE,wire
from fremont_evidence import WORDS,prefix
from fremont_reference import amount,source
from scale_audit import check
from settle_payer_check import entries
from settle_split_check import digest


def failed(folder,trials,role,year):
    name = f"fremont{year}"
    root = trials/name
    ids,data,_ = source(folder,year,role)
    info = json.loads((root/"assignment").read_bytes())
    check(info["ids"]==ids and info["mode"]==name and set(info["pins"])==set(role))
    check(not (root/"observed").exists() and (root/"started").read_bytes()==wire(
        [role,name,digest((HERE/"fremont_live.py").read_bytes())]))
    result = dict(year=year,role=role,counts={},rows={},stopped=True)
    if role=="AC":
        result["failure"] = json.loads((root/"failure").read_bytes())
        check(result["failure"]["code"]!=0)
    for phase in role:
        path = root/phase
        start,width = {"A":(0,6),"B":(6,10),"C":(16,1)}[phase]
        pin = info["pins"][phase]
        with closing(sqlite3.connect((path/"ledger").resolve().as_uri()+"?mode=ro",uri=True)) as db:
            check(db.execute("PRAGMA integrity_check").fetchall()==[("ok",)])
            check(db.execute("SELECT pin FROM identity").fetchall()==[(pin,)])
            rows = db.execute("SELECT * FROM settlement ORDER BY position").fetchall()
        charges,questions,physical,current = [],[],bytearray(),bytearray()
        check(len(rows)<=8*width)
        for k in range(width*8):
            slot,within = divmod(k,width)
            j = within+start
            task = data[phase][slot][within//2]
            pre = prefix(ids,slot,j)
            y = pack(">I",task[2])
            questions.append([pre,amount(task),task[1],digest(y)])
            current += y
            if k>=len(rows):
                continue
            row = rows[k]
            f = WORDS.index(row[1].split(" ")[-1])
            if phase=="A":
                check(f==1-within%2)
            if phase=="B" and within%2:
                check(f==0)
            check(row==(k,pre+WORDS[f],int(f==(amount(task)>20)),f,20 if f else amount(task)))
            if f:
                charges.append((k,row[1],task[2],20,1))
                physical += pack(">II",k,task[2])
        check((path/"current").read_bytes()==current and (path/"physical").read_bytes()==physical)
        check(wire([name,phase,questions])==(path/"questions").read_bytes() and
              digest((path/"questions").read_bytes())==pin and entries(path,pin)==charges)
        result["counts"][phase] = [len(rows),sum(r[2] for r in rows),len(charges),sum(r[4] for r in rows)]
        result["rows"][phase] = digest(wire(rows))
    return result


if __name__=="__main__":
    folder,trials,role,year = sys.argv[1:]
    value = failed(Path(folder),Path(trials),role,int(year))
    print(json.dumps(value,sort_keys=True,indent=2))
