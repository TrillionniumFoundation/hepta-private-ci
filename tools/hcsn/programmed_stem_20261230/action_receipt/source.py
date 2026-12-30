"""Task producer. No expected answers, future views, or reference outcomes."""
import base64,hashlib,sqlite3,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
TABLE=HERE.parent/"table_bridge"
sys.path.insert(0,str(TABLE))
import wire
PIN=bytes.fromhex('07f76b51c2044b7f267fbaa3d43df1625aa408d8b6b9d9668b981294fd784273')
# Explicit attachment of participant ID to a closed application record.
RECORDS={104:"Birch",108:"Cedar",102:"Elm",106:"Fir",101:"Maple",107:"Oak",103:"Spruce",105:"Willow"}
# Separately entered split times, in a different order from the application.
EVENTS={101:(267,353),102:(438,524),103:(316,403),104:(201,272),
        105:(387,460),106:(624,688),107:(438,490),108:(158,254)}
VERSION=6

def tasks():
    raw=base64.b64decode((TABLE/'PAYLOAD.base64').read_bytes().strip(),validate=True)
    rows,queries=wire.parse(raw,PIN)
    result={}
    for q,a,b in queries:
        status,value=wire.solve(rows,a,b)
        result[q]=value if not status and a[1]==b[1]==0 and value in RECORDS else None
    return result


def db(file,ro=False):
    con=sqlite3.connect(file.as_uri()+("?mode=ro" if ro else "?mode=rwc"),uri=True)
    if ro:con.execute("PRAGMA query_only=ON")
    return con


def make(file,cases):
    con=db(file)
    con.executescript("""
      CREATE TABLE jobs(slot INTEGER PRIMARY KEY,q INTEGER,person INTEGER,record INTEGER,version INTEGER,allowed INTEGER);
      CREATE TABLE events(slot INTEGER PRIMARY KEY,subject INTEGER,version INTEGER,start INTEGER,stop INTEGER);
    """)
    for slot,scene,arm,q,who in cases:
        if who is None:continue
        version=VERSION-int(scene=="old_task")
        record=list(RECORDS).index(who)
        con.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?)",(slot,q,who,record,version,int(scene!="forbidden")))
        if scene=="missing_event":continue
        a,b=EVENTS[who]
        subject=who if scene!="alias_event" else 101+((who-100)%8)
        if scene in ("bad_event","common"):b+=3
        if scene=="twin_record" and who==102:subject=101
        age=VERSION-int(scene=="old_event")
        con.execute("INSERT INTO events VALUES(?,?,?,?,?)",(slot,subject,age,a,b))
    con.commit()
    con.close()
