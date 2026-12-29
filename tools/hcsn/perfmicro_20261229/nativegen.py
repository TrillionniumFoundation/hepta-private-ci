"""Assemble the offline SQLx component using the verified source and migration list."""
import json,sys
from pathlib import Path
from hashlib import sha256
from lookup import check,inputs
from onebind import generate
from sqlcost import read
HERE=Path(__file__).resolve().parent
def build(root,pins,output):
    names,sql,source=inputs(root,pins)
    cargo=read(root,'codex-rs/hepta-memory/Cargo.toml','6ba04f39f78e7d6295c9922d279e37e0492180f2')
    check('serde_json = { workspace = true }' in cargo.split('[dev-dependencies]')[0],'JSON dependency')
    files={'Cargo.toml':sha256(cargo.encode()).hexdigest(),'src/cognitive_store.rs':sha256(source.encode()).hexdigest()}
    files.update({p.removeprefix('codex-rs/hepta-memory/'):h for p,h in json.loads(pins.read_bytes())['sha256'].items()
                  if p.startswith('codex-rs/hepta-memory/migrations/') and p.endswith('.sql')})
    check(len(files)==18,'inputs')
    def extract(s):
        return s[s.index("async fn read_required_schema_objects<'c>"):s.index('async fn verify_migration_ledger(')].strip()
    const=source[source.index('const REQUIRED_SCHEMA_OBJECTS'):source.index('const REQUIRED_SCHEMA_ORACLE_SHA256')].strip()
    new=extract(generate(source)).replace('read_required_schema_objects','read_candidate')
    code=(HERE/'lookup.rs').read_text().replace('/* REQUIRED_NAMES */',const).replace('/* BASE_QUERY */',extract(source)).replace('/* JSON_QUERY */',new)
    text=(HERE/'native.in').read_text().replace('__REPLACE_PINS__',repr(dict(sorted(files.items())))).replace('__REPLACE_SOURCE__',repr(code))
    compile(text,'native.py','exec')
    with output.open('xb') as f:f.write(text.encode())
    return dict(script=sha256(text.encode()).hexdigest(),rust=sha256(code.encode()).hexdigest(),size=len(text.encode()))
if __name__=='__main__':
    if not __debug__:raise ValueError('assertions required')
    print(json.dumps(build(*map(Path,sys.argv[1:])),indent=2,sort_keys=True))
