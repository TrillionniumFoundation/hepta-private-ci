"""Separate read-only SQL inventory. No dependency on the live worker or learner."""
from hashlib import sha256
import json,sqlite3

def seal(x):
    return sha256(json.dumps(x,ensure_ascii=False,allow_nan=False,sort_keys=True,
                             separators=(',',':')).encode()).hexdigest()

def demand(ok):
    if not ok:raise ValueError('unexpected logical database contents')

def receipt(path,expected,withdrawn_decisions,active_rows):
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,isolation_level=None)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('BEGIN')
        columns={'current':['id','mark'],'history':['rev','digest'],'live':['grp','decision','x','y']}
        names={n for n, in db.execute("SELECT name FROM sqlite_schema WHERE type='table'")}
        demand(names==set(columns))
        for n,keys in columns.items():
            demand([v[1] for v in db.execute('PRAGMA table_info('+n+')')]==keys)
        one=db.execute('SELECT id,mark FROM current').fetchall()
        demand(len(one)==1 and one[0][0]==1)
        mark=json.loads(one[0][1])
        demand(set(mark)=={'epoch','rev','groups','retired'})
        demand(mark['epoch']==expected['epoch'])
        history=db.execute('SELECT rev,digest FROM history ORDER BY rev').fetchall()
        demand(all(type(k)==int and 0<k<=mark['rev'] and type(s)==str and len(s)==64
                   and set(s)<=set('0123456789abcdef') for k,s in history))
        demand(history[-1]==(mark['rev'],seal(mark)))
        records=db.execute('SELECT grp,decision,x,y FROM live ORDER BY grp,decision').fetchall()
        grouped={}
        for g,d,x,y in records:grouped.setdefault(g,[]).append([d,x,y])
        for g,items in grouped.items():
            demand(mark['groups'][g]==[len(items),seal([mark['epoch'],g,items])])
        withdrawn_hits=sum(d in withdrawn_decisions for _,d,_,_ in records)
        ledger_hits=sum(d in str((one,history)) for d in withdrawn_decisions)
        missing=set(expected['groups'])-set(grouped)
        equal=mark==expected
        if not equal:code='old_mark'
        elif withdrawn_hits or ledger_hits:code='retained'
        elif missing:code='missing_live_group'
        elif grouped!=active_rows:code='active_row_difference'
        else:code='complete'
        return dict(mark=seal(mark),revision=mark['rev'],expected_revision=expected['rev'],
            logical_inventory=seal([one,history,records]),history_digest=seal(history),
            history_revisions=len(history),withdrawn_decisions_present=withdrawn_hits,
            withdrawn_ids_in_metadata=ledger_hits,missing_groups=len(missing),
            live_rows=len(records),audit=code)
    finally:db.close()
