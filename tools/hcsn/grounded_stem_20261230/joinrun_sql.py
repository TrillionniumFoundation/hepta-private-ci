"""Render or check one SELECT for a synthetic JoinRun. No external endpoint or filesystem writes."""
import base64
import io
from pathlib import Path
import re
import sqlite3
import struct
import sys
from zipfile import ZipFile
from hashlib import sha256
import json
from contextlib import closing
from copy import deepcopy

HERE = Path(__file__).resolve().parent
READER = "99568f09fff872ca2d3d4354c83b7ae6fb10e9cde26995acebd527f18bef509f"


def must(ok, key):
    if not ok:
        raise ValueError(key)


def digest(b):
    return sha256(b).hexdigest()


def source():
    must(digest((HERE/"joinrun_receive.py").read_bytes()) == READER, "reader")
    sys.path.insert(0, str(HERE))
    import joinrun_receive
    must(Path(joinrun_receive.__file__).resolve() == HERE/"joinrun_receive.py", "import")
    return joinrun_receive


def material(w, bundle, anchor):
    reader = w.replay(bundle)
    o = json.loads((HERE/"kroute_packet.json").read_bytes())
    packed = bytearray(base64.b64decode(o["old"], validate=True))
    for i, segment in struct.iter_unpack("<H12s", base64.b64decode(o["patch"], validate=True)):
        packed[12*(i-1):12*i] = segment
    data = bytearray()
    for (addr,) in struct.iter_unpack("<12s", packed):
        n = int.from_bytes(addr, "little")
        for _ in range(27):
            n, rem = divmod(n, 11)
            data.extend(struct.pack("<f", rem))
        must(not n, "digits")
    h = bundle["prepare"]["header"]
    must(digest(data) == h["weight"], "K bytes")
    header = [[h["sid"], anchor, h["model"], h["weight"], h["packet"], h["program"], h["trace"],
               h["body"], h["plan"], bundle["opening"], bundle["closing"]["terminal"]]]
    calls = [[j, *args, *out, steps, width, int(finite)]
             for j, (args, out, steps, width, finite) in enumerate(bundle["prepare"]["calls"])]
    books, sheets, ledgers = [], [], []
    for n, evt in enumerate(bundle["events"]):
        blob = base64.b64decode(evt["content"], validate=True)
        with ZipFile(io.BytesIO(blob)) as z:
            binding = dict(w.table(w.parse_xml(z, w.FILES[1]), (len(h), 2)))
            cities = w.table(w.parse_xml(z, w.FILES[2]), (27, 4))[1:]
            ledger = w.table(w.parse_xml(z, w.FILES[0]), (7, 5))[1:]
        a = bundle["acks"][n]
        books.append([n, binding["sid"], binding["weight"], binding["body"], binding["trace"],
                      a["previous"], a["base"], a["archive"], a["size"], a["rows"], a["total"],
                      digest(w.key(a)), blob])
        sheets.extend([[n, j, *r] for j, r in enumerate(cities)])
        ledgers.extend([[n, *r] for r in ledger])
    return dict(meta=header, k=[[bytes(data)]], entries=[[j, *item] for j, item in enumerate(o["queries"])],
                vocab=o["lex"], calls=calls, books=books, cities=sheets, ledgers=ledgers), reader.ref


def literal(x):
    if type(x) is int and 0 <= x < 1000000:
        return str(x)
    if type(x) is bytes and 0 < len(x) <= 109836:
        return "X'"+x.hex()+"'"
    must(type(x) is str and re.fullmatch("[A-Za-z0-9 ]{1,64}", x), "literal")
    return "'"+x+"'"


def query(s):
    def values(name, cols, rows):
        must(all(len(r) == len(cols.split(",")) for r in rows), "arity "+name)
        return name+"("+cols+") AS (VALUES\n"+",\n".join("("+",".join(map(literal, r))+")" for r in rows)+")"
    def series(pre, n):
        return ",".join(pre+str(i) for i in range(n))
    parts = [
        values("meta", "sid,anchor,model,weight,packet,program,trace,body,plan,opening,terminal", s["meta"]),
        values("physical", "raw", s["k"]),
        values("mapping", "f,d", [[struct.pack("<f", i), i] for i in range(11)]),
        values("entries", "j,addr,city", s["entries"]),
        values("vocab", "id,kind,code", s["vocab"]),
        values("calls", "idx,addr,"+series("sym", 29)+",pos,correction,"+series("val", 7)+",steps,width,finite", s["calls"]),
        values("books", "g,sid,weight,body,trace,prev,base,archive,nbytes,rowdigest,tot,receipt,raw", s["books"]),
        values("cities", "g,j,city,country,region,money", s["cities"]),
        values("ledgers", "g,region,initial,stock,delta,generation", s["ledgers"]),
    ]
    pivots = ",\n".join(f"max(CASE WHEN p={j} THEN d END) AS d{j}" for j in range(27))
    words = ",".join(f"d{j}+11*d{j+1}+121*d{j+2} AS w{j//3}" for j in range(0, 24, 3))
    symbols = "\nAND ".join(f"c.sym{j}=(v.d{j}+(c.idx%24={j}))%11" for j in range(29))
    returns = " AND ".join(f"c.val{j}=v.w{j+1}" for j in range(7))
    sql = "WITH RECURSIVE\n"+",\n".join(parts)+f""",
addresses(i) AS (VALUES(1) UNION ALL SELECT i+1 FROM addresses WHERE i<1017),
positions(p) AS (VALUES(0) UNION ALL SELECT p+1 FROM positions WHERE p<26),
samples AS MATERIALIZED (
 SELECT i,p,substr(raw,1+4*(27*(i-1)+p),4) AS fragment FROM addresses CROSS JOIN positions CROSS JOIN physical
),
digits AS MATERIALIZED (
 SELECT i,p,(p+1)%11 AS x,(p+1)/11 AS y,m.d AS d FROM samples JOIN mapping m ON m.f=fragment
),
pivoted AS MATERIALIZED (
 SELECT i,{pivots},
 sum(CASE WHEN p<24 THEN d ELSE 0 END)%11 AS a,
 sum(CASE WHEN p<24 THEN d*x ELSE 0 END)%11 AS b,
 sum(CASE WHEN p<24 THEN d*y ELSE 0 END)%11 AS c,
 sum(CASE WHEN p<24 THEN d*(x*x+y*y) ELSE 0 END)%11 AS d27
 FROM digits GROUP BY i HAVING count(*)=27
),
decoded AS MATERIALIZED (
 SELECT *,{words},(b+c)%11 AS d28 FROM pivoted WHERE a=d24 AND b=d25 AND c=d26
),
edges AS MATERIALIZED (SELECT * FROM decoded WHERE i=w0),
routes AS MATERIALIZED (
 SELECT e.j,e.addr,e.city,x.w2 AS owner,ct.code AS country,rg.code AS region,cu.code AS money
 FROM entries e JOIN edges x ON x.i=e.addr JOIN edges y ON y.i=x.w2
 JOIN vocab ct ON ct.id=x.w2 AND ct.kind='country'
 JOIN vocab rg ON rg.id=y.w3 AND rg.kind='region'
 JOIN vocab cu ON cu.id=y.w4 AND cu.kind='money'
),
legs AS (SELECT 2*j AS idx,addr FROM routes UNION ALL SELECT 2*j+1,owner FROM routes),
correct AS MATERIALIZED (
 SELECT l.idx FROM legs l JOIN calls c ON c.idx=l.idx AND c.addr=l.addr JOIN edges v ON v.i=l.addr
 WHERE c.pos=c.idx%24+1 AND c.correction=10 AND c.steps=420 AND c.width=64 AND c.finite=1
 AND {symbols}
 AND {returns}
),
checked_cities AS (
 SELECT s.g,s.j FROM cities s JOIN routes r ON r.j=s.j
 WHERE s.city=r.city AND s.country=r.country AND s.region=r.region AND s.money=r.money
),
counts AS (SELECT region,10*count(*) AS gain FROM routes GROUP BY region),
derived AS MATERIALIZED (
 SELECT b.g,c.region,100 AS initial,100+(b.g=1)*c.gain AS stock,(b.g=1)*c.gain AS delta,b.g AS generation
 FROM books b CROSS JOIN counts c
),
matched AS (
 SELECT a.* FROM derived a JOIN ledgers b
 USING (g,region,initial,stock,delta,generation)
),
chain AS (
 SELECT a.g FROM books a CROSS JOIN meta h LEFT JOIN books p ON p.g=a.g-1
 WHERE a.sid=h.sid AND a.body=h.body AND a.weight=h.weight AND a.trace=h.trace
 AND length(a.raw)=a.nbytes AND a.prev=coalesce(p.receipt,h.opening)
 AND a.base=coalesce(p.archive,'absent') AND (a.g<2 OR a.receipt=h.terminal)
 AND a.tot=(SELECT sum(stock) FROM derived d WHERE d.g=a.g)
),
gate(ok) AS (
 SELECT (SELECT count(*) FROM edges)=1017 AND (SELECT count(*) FROM routes)=26
 AND (SELECT count(DISTINCT idx) FROM correct)=52
 AND (SELECT count(*) FROM checked_cities)=78 AND (SELECT count(*) FROM matched)=18
 AND (SELECT count(*) FROM chain)=3
),
reply(k,n,sub,line) AS (
 SELECT 0,0,'','A|'||sid||'|'||anchor||'|'||model||'|'||weight||'|'||packet||'|'||program||'|'||
 trace||'|'||body||'|'||plan||'|'||opening||'|'||terminal FROM meta
 UNION ALL SELECT 1,0,'','W|'||hex(raw) FROM physical
 UNION ALL SELECT 2,j,'','C|'||j||'|'||city||'|'||country||'|'||region||'|'||money FROM routes
 UNION ALL SELECT 3,g,'','T|'||g||'|'||sid||'|'||archive||'|'||receipt||'|'||nbytes||'|'||hex(raw) FROM books
 UNION ALL SELECT 4,g,region,'L|'||g||'|'||region||'|'||initial||'|'||stock||'|'||delta||'|'||generation FROM derived
)
SELECT line FROM reply CROSS JOIN gate WHERE ok ORDER BY k,n,sub;
"""
    must(sql.count(";") == 1 and not any(l.strip().startswith(".") for l in sql.splitlines()), "single query")
    return sql.encode("ascii")


def expected(s):
    def line(*items):
        return "|".join(map(str, items))+"\n"
    reply = [line("A", *s["meta"][0]), line("W", s["k"][0][0].hex().upper())]
    reply.extend(line("C", *row[1:]) for row in s["cities"] if row[0] == 0)
    reply.extend(line("T", row[0], row[1], row[7], row[11], row[8], row[12].hex().upper()) for row in s["books"])
    reply.extend(line("L", *row) for row in s["ledgers"])
    return "".join(reply).encode("ascii")


def variant(initial, kind):
    s = deepcopy(initial)
    if kind == "city":
        a, b = s["cities"][26:28]
        a[3:], b[3:] = b[3:], a[3:]
    elif kind == "ledger":
        a, b = s["ledgers"][6], s["ledgers"][8]
        a[3:5], b[3:5] = b[3:5], a[3:5]
    elif kind == "symbol":
        s["calls"][0][3] = (s["calls"][0][3]+1) % 11
    elif kind == "result":
        s["calls"][0][34] = 0
    elif kind == "steps":
        s["calls"][1][-3] = 419
    elif kind == "sid":
        s["books"][1][1] = "0"*32
    elif kind == "prev":
        s["books"][2][5] = s["books"][0][11]
    elif kind == "base":
        s["books"][2][6] = s["books"][0][7]
    elif kind == "parity":
        raw = bytearray(s["k"][0][0])
        old = struct.unpack_from("<f", raw, 24*4)[0]
        struct.pack_into("<f", raw, 24*4, (old+1) % 11)
        s["k"][0][0] = bytes(raw)
    elif kind == "archive":
        raw = bytearray(s["books"][1][-1])
        raw[100] ^= 1
        s["books"][1][-1] = bytes(raw)
    else:
        raise ValueError("variant")
    must(s != initial, "ineffective control "+kind)
    return s


def execute(statement):
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as con:
        con.execute("PRAGMA temp_store=MEMORY")
        con.execute("PRAGMA query_only=ON")
        out = "".join(line+"\n" for line, in con.execute(statement.decode("ascii")))
        must(con.total_changes == 0, "changes")
        return out.encode("ascii")


def run(mode, anchor):
    w = source()
    bundle = w.read_line()
    must(digest(w.key(bundle)+b"\n") == anchor, "anchor")
    data, ref = material(w, bundle, anchor)
    sql = query(data)
    goal = expected(data)
    response = sys.stdin.buffer.read(360001)
    if mode == "--verify":
        must(response == goal, "receipt")
        local = None
    else:
        must(response == b"", "input")
        if mode == "--emit":
            sys.stdout.buffer.write(sql)
            return
        must(mode == "--local", "mode")
        response = execute(sql)
        must(response == goal, "local")
        refused = {}
        for kind in ("city", "ledger", "symbol", "result", "steps", "sid", "prev", "base", "parity", "archive"):
            changed = variant(data, kind)
            o = execute(query(changed))
            if kind == "archive":
                # SQL lacks the XLSX parser. Only the byte echo to the trusted host can reject this.
                must(o == expected(changed) and o != goal, "byte change")
                refused[kind] = "host"
            else:
                must(o == b"", kind)
                refused[kind] = "SQL"
        local = dict(sqlite=sqlite3.sqlite_version, negatives=refused)
    w.emit(dict(sid=ref["header"]["sid"], anchor=anchor, opening=bundle["opening"], closing=bundle["closing"],
                model=ref["header"]["model"], weight=ref["header"]["weight"], trace=ref["header"]["trace"],
                body=ref["header"]["body"], rows=[a["rows"] for a in bundle["acks"]],
                archives=[a["archive"] for a in bundle["acks"]], sums=[a["total"] for a in bundle["acks"]],
                query=digest(sql), query_bytes=len(sql), stdout=digest(response), stdout_bytes=len(response),
                lines=len(response.splitlines()), roundtrip_k_bytes=len(data["k"][0][0]),
                roundtrip_book_bytes=[r[8] for r in data["books"]], local=local))


if __name__ == "__main__":
    must(sys.flags.isolated and sys.dont_write_bytecode and len(sys.argv) == 3, "use -IB")
    run(sys.argv[1], sys.argv[2])
