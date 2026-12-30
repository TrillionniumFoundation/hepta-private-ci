"""SQLite reader: expand 5-bit symbols on the destination and commit numbered drafts."""
from edge_sql import require


def packet(rows):
    require(type(rows)==list and 0<len(rows)<=256 and len(rows)%2==0 and all(
        len(r)==28 and all(type(u)==int and 0<=u<=31 for u in r) for r in rows),"messages")
    values=[(i,j,u) for i,row in enumerate(rows) for j,u in enumerate(row+[0,0])]
    inserts=[]
    for start in range(0,len(values),96):
        inserts.append("INSERT INTO symbol VALUES "+",".join(
            "(%d,%d,%d)"%v for v in values[start:start+96])+";")
    # Payload bytes after the first four tag bits; place three digits in a 15 bit window.
    args=[(j,(4+8*j)//5,7-(4+8*j)%5) for j in range(17)]
    positions=",".join("(%d,%d,%d)"%v for v in args)
    digits=",".join("MAX(CASE WHEN pos=%d THEN b END) AS c%d"%(j,j) for j in range(17))
    cols=",".join("c%d"%i for i in range(1,17))
    # Only validated local IDs and symbols enter this program. No user text as SQL.
    setup="""
BEGIN;
CREATE TABLE symbol (id INTEGER, j INTEGER, v INTEGER,PRIMARY KEY(id,j));
"""+"\n".join(inserts)+"""
CREATE TABLE raw AS WITH offsets(pos,k,shift) AS (VALUES """+positions+""")
SELECT a.id AS id,pos,((a.v*1024+b.v*32+c.v)>>shift)&255 AS b
FROM offsets JOIN symbol a ON a.j=k
JOIN symbol b ON b.id=a.id AND b.j=k+1
JOIN symbol c ON c.id=a.id AND c.j=k+2;
CREATE TABLE expanded AS SELECT id,"""+digits+""" FROM raw GROUP BY id;
CREATE TABLE incoming AS SELECT id, (SELECT v>>1 FROM symbol s WHERE s.id=e.id AND j=0) AS tag,
 c0>>5 AS kind,(c0>>4)&1 AS lang,c0&15 AS n,"""+cols+"""
 FROM expanded e;
CREATE TABLE draft(id INTEGER PRIMARY KEY,tag INT CHECK(tag=10+id%2),kind INT CHECK(kind BETWEEN 1 AND 7),
 lang INT CHECK(lang IN(0,1)),n INT CHECK(n BETWEEN 1 AND 14),"""+cols+""");
CREATE TABLE audit(step INTEGER PRIMARY KEY,cardinality INTEGER);
COMMIT;
"""
    batch="INSERT INTO draft SELECT * FROM incoming ORDER BY id;"
    replay="INSERT OR IGNORE INTO draft SELECT * FROM incoming ORDER BY id;"
    audit=lambda i:"INSERT INTO audit SELECT %d,count(*) FROM draft;"%i
    # Staged work rolls back once. Then commit a batch and replay the same input.
    # Test a mismatching retry under the same ID separately, before accepting it.
    statement=setup+"BEGIN;"+batch+"ROLLBACK;"+audit(0)+"BEGIN;"+batch+"COMMIT;"+audit(1)
    statement+="BEGIN;"+replay+"COMMIT;"+audit(2)+"""
BEGIN;
UPDATE incoming SET c1=(c1+1)%256 WHERE id=0;
CREATE TABLE conflicts AS SELECT count(*) AS k FROM (
 SELECT * FROM incoming EXCEPT SELECT * FROM draft
);
INSERT OR REPLACE INTO draft SELECT * FROM incoming WHERE (SELECT k FROM conflicts)=0;
COMMIT;
"""
    query=("SELECT d.*,"+",".join("(SELECT cardinality FROM audit WHERE step=%d)"%i for i in range(3))+
           ",(SELECT k FROM conflicts) FROM draft d ORDER BY d.id;")
    return statement,query


def validate(reply,rows):
    require(len(reply)==len(rows),"row count")
    result=[]
    for i,(rec,words) in enumerate(zip(reply,rows)):
        require(len(rec)==25 and tuple(rec[-4:])==(0,len(rows),len(rows),1),"transaction audit")
        ix,tag,op,lang,n=rec[:5]
        require(ix==i and tag==10+i%2 and 1<=n<=14 and 1<=op<=7 and lang in (0,1),"readback")
        data=bytes([tag,(op<<5)|(lang<<4)|n]+list(rec[5:21]))
        require(int.from_bytes(data,"big")==sum(u<<(5*(27-j)) for j,u in enumerate(words)),
                "stored bytes differ")
        result.append((op,lang,bytes(rec[5:5+n])))
    return result
