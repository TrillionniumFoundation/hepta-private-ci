// Includes the original helpers and the two validation functions above.
async fn step(db: &mut SqliteConnection, arm: usize) -> (u64,u64,Result<(),CognitiveStoreError>) {
    let start=cpu();
    let rows=if arm<2 {
        read_required_schema_objects(&mut *db).await.unwrap()
    } else {
        read_candidate(&mut *db).await.unwrap()
    };
    let fetched=cpu();
    let result=if arm%2==0 { owned(rows) } else { borrowed(rows) };
    let validated=cpu();
    (fetched-start, validated-fetched, result)
}
async fn same(db: &mut SqliteConnection, required: Option<&str>) {
    let mut variants=Vec::new();
    for arm in 0..4 {
        let (_,_,r)=step(db,arm).await;
        match required {
            None => assert!(r.is_ok(),"{r:?}"),
            Some(msg) => assert!(matches!(&r,Err(CognitiveStoreError::Corrupt(s)) if s.contains(msg)), "{r:?}"),
        }
        variants.push(format!("{r:?}"));
    }
    assert!(variants.iter().all(|e| e==&variants[0]));
}
async fn verdicts(image:&[u8]) {
    std::fs::write("oracle.sqlite",image).unwrap();
    let mut db=connect("oracle.sqlite").await;
    same(&mut db,None).await;
    sqlx::query("CREATE TRIGGER cognitive_meta AFTER INSERT ON memory_heads BEGIN SELECT 1; END")
        .execute(&mut db).await.unwrap();
    same(&mut db,None).await;
    sqlx::query("PRAGMA reverse_unordered_selects=ON").execute(&mut db).await.unwrap();
    same(&mut db,Some("wrong definition class")).await;
    sqlx::query("DROP TRIGGER cognitive_meta").execute(&mut db).await.unwrap();
    same(&mut db,None).await;
    sqlx::query("DROP INDEX kg_projection_generation_semantics_digest_lookup")
        .execute(&mut db).await.unwrap();
    same(&mut db,Some("is missing")).await;
    sqlx::query("CREATE VIEW kg_projection_generation_semantics_digest_lookup AS SELECT 1 AS value")
        .execute(&mut db).await.unwrap();
    same(&mut db,Some("wrong definition class")).await;
    sqlx::query("DROP VIEW kg_projection_generation_semantics_digest_lookup")
        .execute(&mut db).await.unwrap();
    sqlx::query("CREATE INDEX kg_projection_generation_semantics_digest_lookup ON memory_heads((1))")
        .execute(&mut db).await.unwrap();
    same(&mut db,Some("definition oracle mismatch")).await;
    db.close().await.unwrap();
}
async fn run() {
    let image=std::fs::read("seed.sqlite").unwrap();
    let (version,reference)=controls(&image).await;
    assert_eq!(reference.len(),131);
    verdicts(&image).await;
    let bytes:usize=reference.iter().map(|row|row.2.as_ref().unwrap().len()).sum();
    let order=[[0usize,1,3,2],[1,2,0,3],[2,3,1,0],[3,0,2,1]];
    let mut series=Vec::new();
    for r in 0..4 {
        let mut aggregate=[[0u64;5];4];
        let mut runs=[0usize;4];
        for i in 0..64 {
            for arm in order[(r+i)%4] {
                let path=format!("case-{r}-{i}-{arm}.sqlite");
                let start=cpu();
                std::fs::write(&path,&image).unwrap();
                let mut db=connect(&path).await;
                let check:Vec<String>=sqlx::query_scalar("PRAGMA quick_check(1)").fetch_all(&mut db).await.unwrap();
                assert_eq!(check,vec!["ok".to_string()]);
                assert!(sqlx::query("PRAGMA foreign_key_check").fetch_all(&mut db).await.unwrap().is_empty());
                let opened=cpu();
                let (fetch,hash,result)=step(&mut db,arm).await;
                result.unwrap();
                let after=cpu();
                db.close().await.unwrap();
                std::fs::remove_file(&path).unwrap();
                let stop=cpu();
                let outside=(after-opened).checked_sub(fetch+hash).unwrap();
                for (dst,v) in aggregate[arm].iter_mut().zip([opened-start,fetch,hash,outside,stop-after]) {
                    *dst+=v;
                }
                runs[arm]+=1;
            }
        }
        assert_eq!(runs,[64;4]);
        series.push(aggregate);
    }
    println!("{}",serde_json::json!({
        "component":"new SQLite copies with SQLx schema validation",
        "sqlite":version,"arms":["required_owned","required_borrowed","json_owned","json_borrowed"],
        "ns":["copy_open_pragmas","lookup","validate","unassigned","close_remove"],
        "series_ns":series,"queries":1024,"per_arm_per_block":64,
        "sql_bytes":bytes,"direct_checks":655,"oracle_controls":28,
        "agentd":false,"qualification":false
    }));
}
fn main() {
    tokio::runtime::Builder::new_current_thread().enable_all().build().unwrap().block_on(run());
}
