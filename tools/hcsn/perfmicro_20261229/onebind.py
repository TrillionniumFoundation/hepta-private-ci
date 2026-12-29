"""Compare an ordered JSON name vector to individual binds within one SQLite statement."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha1,sha256
import json,sqlite3,sys
from lookup import MEM,SOURCE,NEW,check,inputs,seed,controls,experiment,statements,connection
QUERY='''WITH required_names(name, ordinal) AS (
             SELECT value, key FROM json_each(?)
         '''+NEW
def queries(names):
    original=statements(names)[0]
    return original,(QUERY,(json.dumps(names,separators=(',',':')),))
def extra(vault,names):
    key='kg_projection_generation_semantics_digest_lookup'
    methods=queries(names)
    results={}
    with connection(vault) as db:
        for k,q in [('missing','DROP INDEX '+key),('wrong','CREATE VIEW '+key+' AS SELECT 1 AS value')]:
            db.execute(q)
            checks=[]
            for setting in (0,1):
                db.execute('PRAGMA reverse_unordered_selects='+str(setting))
                a,b=(db.execute(*op).fetchall() for op in methods)
                individually=[db.execute('SELECT rowid,type,sql FROM sqlite_schema WHERE name=?',(n,)).fetchone()
                              or (None,None,None) for n in names]
                check(a==b==individually,'independent selection')
                checks.append(a[names.index(key)][1])
            check(checks==[None,None] if k=='missing' else checks==['view','view'],'class')
            results[k]=checks
    return results
def generate(src):
    start=src.index('    let mut query =',src.index("async fn read_required_schema_objects<'c>"))
    end=src.index('    // One requested name always yields one row',start)
    fix='''    // The vector contains only the compiled inventory, never owner data.
    let names = REQUIRED_SCHEMA_OBJECTS
        .iter()
        .map(|(name, _)| *name)
        .collect::<Vec<_>>();
    let encoded = serde_json::to_string(&names).map_err(unavailable)?;
    let rows = sqlx::query(
        "'''+QUERY+'''",
    )
    .bind(encoded)
    .fetch_all(db)
    .await
    .map_err(unavailable)?;
'''
    check('query.build().fetch_all(db)' in src[start:end],'lookup')
    return src[:start]+fix+src[end:]
def test(root,pins):
    names,sql,src=inputs(root,pins)
    proposed=generate(src).encode()
    with TemporaryDirectory() as d:
        target=Path(d)/'empty.sqlite'
        rows,b=seed(target,names,sql,queries)
        checked=controls(target,names,queries)
        checked['classes']=extra(target,names)
        timings=experiment(target,names,rows,b,queries)
    return dict(component='sqlite3',version=sqlite3.sqlite_version,qualification=False,agentd=False,
                source_blob=MEM,proposed_sha256=sha256(proposed).hexdigest(),compiled=False,
                migrations=len(sql),required_names=len(names),controls=checked,timings=timings)
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(test(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
