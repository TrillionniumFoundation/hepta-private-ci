// The new process receives a query key, the generation's numerical binding and a fixture name.
// It gets no checkpoint answers, model results, or parent HIA response bytes.
fn diagnostic_child(plan:&Plan,root:std::path::PathBuf) {
    use crate::temporal_trace_v2::diagnostic;
    use std::io::Seek as _;
    assert_eq!(root.parent(),Some(std::env::temp_dir().as_path()));
    let name=root.file_name().unwrap().to_str().unwrap();
    assert!(name.starts_with("hepta-cell-journal-"));
    assert!(!root.is_symlink() && root.join("typed").is_file() && root.join("witness").is_file());
    let mode=checked(std::env::var("HCSN_DIAG_MODE"));
    let child=std::mem::ManuallyDrop::new(Fixture(root));
    let f=&*child;
    let meta:Value=checked(serde_json::from_slice(&checked(std::fs::read(f.0.join("query.json")))));
    let g=meta["epoch"].as_u64().unwrap() as usize;
    assert!(g<2);
    let parent=if g==0 {Digest32::ZERO} else {digest(meta["parent"].as_str().unwrap())};
    let age=generation_plan(plan,g,meta["start"].as_str().unwrap());
    let table:Table=(0..7).map(|i|partition_with_trace(i,&age,parent,true)).collect();
    let scope=table[1].scope.clone();
    let query=crate::CellHistoricalCheckpointQueryV1 {
        scope:scope.clone(),operation_id:id("online-test-1"),
        semantic_request_digest:digest(meta["semantic"].as_str().unwrap()),
        commit_frame_anchor:crate::JournalAnchor {
            sequence:meta["sequence"].as_u64().unwrap(),
            checkpoint_digest:digest(meta["anchor"].as_str().unwrap()),
        },
    };
    let frozen=frame_hash(f);
    diagnostic::open(&mode);
    let mut host=checked(owner(f,table.clone()));
    let cursor=checked(host.file.stream_position());
    diagnostic::begin_read();
    let outcome=host.witnessed_history(std::slice::from_ref(&query));
    let mut latest=vec![];
    let first;
    let status;
    if mode=="clean" {
        let found=checked(outcome);
        assert_eq!(found.checkpoints.len(),1);
        assert_eq!(found.checkpoints[0].commit_frame_anchor,query.commit_frame_anchor);
        assert_eq!(found.checkpoints[0].partition_snapshot.revision,1);
        first=found.checkpoints[0].receipt.checkpoint_after.to_string();
        for part in &table {
            let snapshot=checked(host.snapshot(&part.scope));
            assert_eq!(snapshot.revision,16);
            latest.push(snapshot.checkpoint.unwrap().digest().to_string());
        }
        status="recovered";
    } else {
        assert_eq!(outcome,Err(CellExecutionError::JournalCorrupt));
        assert!(!host.healthy);
        assert_eq!(host.snapshot(&scope),Err(CellExecutionError::CommitUncertain));
        assert_eq!(host.witnessed_history(std::slice::from_ref(&query)),Err(CellExecutionError::CommitUncertain));
        first=String::new();
        status="JournalCorrupt->CommitUncertain";
    }
    assert_eq!(checked(host.file.stream_position()),cursor);
    assert_eq!(frame_hash(f),frozen);
    drop(host);
    let result=json!({"status":status,"first":first,"latest":latest,"trial":diagnostic::finish(),
                      "disk":frozen.to_string()});
    checked(std::fs::write(f.0.join(format!("{mode}.json")),checked(serde_json::to_vec(&result))));
}

fn check_damage(
    f:&Fixture,g:usize,parent:Digest32,age:&Epoch,queries:&[crate::CellHistoricalCheckpointQueryV1],
    expected:&[CellDecisionReceiptV1],latest:&[Digest32;7],
)->Value {
    let query=&queries[110]; // 112 reverse-ordered commits. Original item 1 is the first Memory call.
    assert_eq!(query.operation_id,id("online-test-1"));
    assert_eq!(query.scope,expected[1].scope);
    let packet=json!({"epoch":g,"parent":parent.to_string(),"start":age.start_state,
        "semantic":query.semantic_request_digest.to_string(),
        "sequence":query.commit_frame_anchor.sequence,"anchor":query.commit_frame_anchor.checkpoint_digest.to_string()});
    checked(std::fs::write(f.0.join("query.json"),checked(serde_json::to_vec(&packet))));
    let frozen=frame_hash(f);
    let mut panels=vec![];
    for mode in ["guard","journal","clean"] {
        let run=checked(Command::new(checked(std::env::current_exe()))
            .args(["--exact","CASE_NAME","--test-threads=1","--nocapture"])
            .env("HCSN_DIAG_FIXTURE",&f.0).env("HCSN_DIAG_MODE",mode)
            .stdin(Stdio::null()).output());
        assert!(run.status.success(),"diagnostic {} {:?} {:?}",mode,
            String::from_utf8_lossy(&run.stderr),String::from_utf8_lossy(&run.stdout));
        assert!(String::from_utf8_lossy(&run.stdout).contains("1 passed; 0 failed;"));
        let raw=checked(std::fs::read(f.0.join(format!("{mode}.json"))));
        let observation:Value=checked(serde_json::from_slice(&raw));
        assert_eq!(frame_hash(f),frozen);
        assert_eq!(observation["disk"],frozen.to_string());
        let checked_values=observation["latest"].as_array().unwrap();
        if mode=="clean" {
            assert_eq!(observation["status"],"recovered");
            assert_eq!(observation["first"],expected[1].checkpoint_after.to_string());
            assert_eq!(checked_values.len(),7);
            for (value,head) in checked_values.iter().zip(latest) {
                assert_eq!(*value,head.to_string());
            }
        } else {
            assert_eq!(observation["status"],"JournalCorrupt->CommitUncertain");
            assert_eq!(checked_values.len(),0);
            assert_eq!(observation["first"],"");
        }
        panels.push(observation);
    }
    json!({"generation":g+1,"request_sequence":query.commit_frame_anchor.sequence,"runs":panels})
}
