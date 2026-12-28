"""Generate the experimental Rust source separately without modifying the tested library."""
from pathlib import Path
from hashlib import sha256
from lineage_source import check
import sys

QUERY='''    let names: Vec<_> = REQUIRED_SCHEMA_OBJECTS.iter().map(|(name, _)| *name).collect();
    let names = serde_json::to_string(&names).map_err(unavailable)?;
    let rows = sqlx::query(
        "WITH required(name, ordinal) AS (
             SELECT value, key FROM json_each(?)
         ), located AS MATERIALIZED (
             SELECT t.name, CASE COUNT(*) WHEN 1 THEN MIN(t.rowid)
                 ELSE (SELECT rowid FROM sqlite_schema WHERE name = t.name LIMIT 1)
             END AS selected
             FROM sqlite_schema t
             WHERE t.name IN (SELECT name FROM required)
             GROUP BY t.name
         )
         SELECT s.rowid AS schema_rowid, s.type, s.sql
         FROM required r
         LEFT JOIN located l ON l.name = r.name
         LEFT JOIN sqlite_schema s ON s.rowid = l.selected
         ORDER BY r.ordinal",
    )
    .bind(names)
    .fetch_all(db)
    .await
    .map_err(unavailable)?;
'''


def experiment(old):
    check(sha256(old).hexdigest()=="4cca6ba216672675d5552d54516c288e1680e2d2ae74222b4e892086ebfc782e")
    raw=old.decode()
    left=raw.index("    let mut query =",raw.index("async fn read_required_schema_objects"))
    right=raw.index("    // One requested name",left)
    new=(raw[:left]+QUERY+raw[right:]).encode()
    check(sha256(new).hexdigest()=="6ba9a35e0a79502e6b21e98659ad7e230433129b3997d4c217ecd2f64ee11fa2")
    return new


if __name__=="__main__":
    sys.stdout.buffer.write(experiment(Path("candidate.rs").read_bytes()))
