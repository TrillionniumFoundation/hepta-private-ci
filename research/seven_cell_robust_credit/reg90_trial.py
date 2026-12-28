"""Compare bounded SQLite catalog queries on a freshly emitted, ownerless database."""
from hashlib import sha256
from pathlib import Path
from time import process_time_ns
import json,os,sqlite3,subprocess,sys,tempfile
from lineage_source import check,digest,wire


def designs(names):
    required="WITH required(name,ordinal) AS (VALUES "+", ".join(["(?, ?)"]*len(names))+")"
    bound=[v for i,s in enumerate(names) for v in (s,i)]
    finish=" SELECT s.rowid AS schema_rowid, s.type, s.sql FROM required r "
    order=" ORDER BY r.ordinal"
    original="LEFT JOIN sqlite_schema s ON s.rowid=(SELECT rowid FROM sqlite_schema WHERE name=r.name LIMIT 1)"
    statements={"original":(required+finish+original+order,bound)}
    found="""SELECT t.name, CASE COUNT(*) WHEN 1 THEN MIN(t.rowid)
        ELSE (SELECT rowid FROM sqlite_schema WHERE name=t.name LIMIT 1) END AS selected
        FROM sqlite_schema t WHERE t.name IN (SELECT name FROM required) GROUP BY t.name"""
    left="LEFT JOIN located l ON l.name=r.name LEFT JOIN sqlite_schema s ON s.rowid=l.selected"
    packed=", located AS MATERIALIZED ("+found+")"
    statements["catalog"]=(required+packed+finish+left+order,bound)
    fast="WITH required(name,ordinal) AS (SELECT value,key FROM json_each(?))"
    statements["json"]=(fast+packed+finish+left+order,[json.dumps(names)])
    singles="WITH required(name) AS (VALUES "+",".join(["(?)"]*len(names))+")"
    select=" SELECT s.rowid AS schema_rowid, s.type, s.sql, l.name FROM located l JOIN sqlite_schema s ON s.rowid=l.selected"
    statements["host"]=(singles+packed+select,names)
    statements["jsonhost"]=(fast+packed+select,[json.dumps(names)])
    # Alternative: one scan for relevant catalog keys, sorted by one ordinary ordinal in the host.
    return statements


def run(exe):
    names=json.loads(Path("reg90_names.json").read_bytes())
    check(len(names)==len(set(names))==131)
    raw=subprocess.check_output([str(exe),"emit"],timeout=35)
    size=int.from_bytes(raw[:8],"little")
    check(len(raw)==901136 and size>0)
    image=raw[8:8+size]
    stmts=designs(names)
    plans={}
    checks=[]
    stats=[]
    with tempfile.TemporaryDirectory() as folder:
        file=Path(folder)/"empty.sqlite"
        file.write_bytes(image)
        cx=sqlite3.connect(file,cached_statements=0)
        check(cx.execute("PRAGMA quick_check(1)").fetchone()==("ok",))
        def evaluate(key):
            rows=cx.execute(*stmts[key]).fetchall()
            if key.endswith("host"):
                byname={row[3]:row[:3] for row in rows}
                check(len(rows)==len(byname)<=131)
                return [byname.get(n,(None,None,None)) for n in names]
            return rows
        def validate(scope):
            for direction in (0,1):
                cx.execute("PRAGMA reverse_unordered_selects="+str(direction))
                reference=[cx.execute("SELECT rowid,type,sql FROM sqlite_schema WHERE name=?",(s,)).fetchone()
                           or (None,None,None) for s in names]
                for key in stmts:
                    check(evaluate(key)==reference)
                checks.append([scope,direction,digest(reference)])
            cx.execute("PRAGMA reverse_unordered_selects=0")
        validate("base")
        for key,(sql,bound) in stmts.items():
            plans[key]=[r[3] for r in cx.execute("EXPLAIN QUERY PLAN "+sql,bound)]
        for step in range(10):
            order=list(stmts)
            k=(step//2)%len(order)
            order=order[k:]+order[:k]
            if step%2:
                order.reverse()
            row={}
            for key in order:
                start=process_time_ns()
                for _ in range(45):
                    items=evaluate(key)
                row[key]=process_time_ns()-start
                check(len(items)==131)
            stats.append(row)
        cx.executescript("""CREATE TRIGGER cognitive_meta AFTER INSERT ON memory_heads BEGIN SELECT 1; END;
            CREATE INDEX schema_batch_extra_index ON memory_heads(revision);""")
        validate("same_name")
        cx.execute("DROP INDEX kg_projection_generation_semantics_digest_lookup")
        validate("missing")
        cx.execute("CREATE VIEW kg_projection_generation_semantics_digest_lookup AS SELECT 1 AS value")
        validate("wrong_class")
        cx.close()
    return dict(version=sqlite3.sqlite_version,fixture=sha256(exe.read_bytes()).hexdigest(),
                names=digest(names),plans=plans,validated=checks,rounds=stats,
                cpu_ns={k:sum(x[k] for x in stats) for k in stmts},per_query=450)


if __name__=="__main__":
    sys.stdout.buffer.write(wire(run(Path(sys.argv[1]).resolve())))
