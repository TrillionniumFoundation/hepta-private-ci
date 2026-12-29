"""Prepare a single qualification-sized component with a real SQLx migration ledger."""
import ast,hashlib,json,sys
from pathlib import Path
import generate as g
INTERMEDIATE='0bf1afd4df87424ee416364a806b8462f684647319d8cbdcdee0a48ea76d57fd'
MODEL='d1f920c54c515d8537325da447c309596ed9e58355654e18ce462e0957a99114'
def build(path,root):
    src=g.read(path,INTERMEDIATE)
    old=g.read(root/'codex-rs/hepta-memory/src/cognitive_store.rs',g.MEMORY)
    model=g.read(root/'codex-rs/hepta-memory/src/cognitive_model.rs',MODEL)
    g.check('pub const COGNITIVE_SCHEMA_VERSION: u32 = 1;' in model,'schema')
    ledger=old[old.index('async fn verify_migration_ledger('):]
    ledger=ledger[:ledger.index('\n}')+2]
    ledger=g.one(ledger,'connection: &mut sqlx::SqliteConnection,',
                 'connection: &mut sqlx::SqliteConnection,\n    migrations_ref: &sqlx::migrate::Migrator,')
    g.check(ledger.count('MIGRATOR')==3,'ledger')
    ledger=ledger.replace('MIGRATOR','migrations_ref')
    owner=g.snippet(old,'        sqlx::query(\n            "INSERT INTO cognitive_meta','        verify_store(&pool,')
    owner=g.one(owner,'i64::from(COGNITIVE_SCHEMA_VERSION)','1_i64')
    owner=g.one(owner,'layout.agent_id().as_str()','"00000000-0000-4000-8000-000000000001"')
    owner=g.one(owner,'.execute(&pool)','.execute(&mut db)')
    owner=g.one(owner,'.map_err(unavailable)?;','.unwrap();')
    parts={n.targets[0].id:ast.literal_eval(n.value) for n in ast.parse(src).body if isinstance(n,ast.Assign)}
    pins=parts['PINS']
    src=g.one(src,'PINS='+repr(pins),'PINS='+repr({**pins,'src/cognitive_model.rs':MODEL}))
    before=parts['RUST']
    after=g.one(before,'async fn run() {',ledger+'''
async fn migrated_seed(migrator:&sqlx::migrate::Migrator) {
    let target="seed.sqlite";
    let options=SqliteConnectOptions::new().filename(target).create_if_missing(true).foreign_keys(true)
        .journal_mode(SqliteJournalMode::Wal).synchronous(SqliteSynchronous::Full);
    let mut d=SqliteConnection::connect_with(&options).await.unwrap();
    migrator.run(&mut d).await.unwrap();
    assert_eq!(migrator.migrations.len(),16);
    assert_eq!(sqlx::query_scalar::<_,i64>("SELECT COUNT(*) FROM cognitive_meta").fetch_one(&mut d).await.unwrap(),0);
    verify_migration_ledger(&mut d,migrator).await.unwrap();
    let cut:(i64,i64,i64)=sqlx::query_as("PRAGMA wal_checkpoint(TRUNCATE)").fetch_one(&mut d).await.unwrap();
    assert_eq!(cut,(0,0,0));
    d.close().await.unwrap();
    assert!(!std::path::Path::new("seed.sqlite-wal").exists());
    assert_eq!(std::fs::metadata(target).unwrap().len(),614400);
}
async fn run() {
    let migrator=sqlx::migrate::Migrator::new(std::path::Path::new("migrations")).await.unwrap();
    migrated_seed(&migrator).await;''')
    after=g.one(after,'                let check:Vec<String>', '                migrator.run(&mut db).await.unwrap();\n'+owner+'                let check:Vec<String>')
    after=g.one(after,'                let opened=cpu();','                verify_migration_ledger(&mut db,&migrator).await.unwrap();\n                let opened=cpu();')
    after=g.one(after,'"queries":1024','"seed_bytes":image.len(),"migrations":16,"queries":1024')
    src=g.one(src,'RUST='+repr(before),'RUST='+repr(after))
    prep=g.snippet(src,'        db=sqlite3.connect','        source=d/')
    src=g.one(src,prep,'''        (d/'migrations').mkdir(mode=0o700)
        copied=0
        for name,h in PINS.items():
            if name.startswith('migrations/'):
                shutil.copyfile(src/name,d/name)
                check(digest(d/name)==h,'copied migration')
                copied+=1
        check(copied==16,'migrations')
''')
    src=g.one(src,"compiler=rustc.stdout.strip(),seed=digest(d/'seed.sqlite'),seed_sqlite=sqlite3.sqlite_version)",
              "compiler=rustc.stdout.strip(),seed_sqlite='SQLx via Rust')")
    src=g.one(src,"rec['result']=json.loads(v.stdout)","rec['seed']=digest(d/'seed.sqlite')\n        rec['result']=json.loads(v.stdout)")
    src=g.one(src,"check(libs(root,pin)[1]==ident,'input drift')",
              "check(libs(root,pin)[1]==ident and all(digest(root/'codex-rs/hepta-memory'/k)==h for k,h in PINS.items()),'input drift')")
    compile(src,'run_sqlx.py','exec')
    return src.encode(),dict(source_sha=g.sha(after.encode()),script_sha=g.sha(src.encode()),
                            bytes=len(src.encode()),guarded_inputs=len(pins)+1,
                            rust_compiled=False,component_executed=False,qualification=False)
if __name__=='__main__':
    data,record=build(*[Path(k).absolute() for k in sys.argv[1:3]])
    with Path(sys.argv[3]).open('xb') as f:f.write(data)
    print(json.dumps(record,indent=2,sort_keys=True))
