
// Only the library's public static-lease API is used for these substitution
// checks. No model or wall clock is exercised by this unit test.
#[cfg(test)]
mod static_binding_tests{
 use super::*;
 #[test]
 fn fixed_slots_check_fields_three_permits_and_one_retirement(){
    let dir=std::env::temp_dir().join(format!("static-grant-unit-{}",std::process::id()));
    std::fs::create_dir(&dir).unwrap();
    let p=Plan{arm:"cell".to_owned(),generation:4,subject:1,object:2,task:3,
        permutation:[2,3,4,5,6,7,1],max_attempts:3};
    let j=p.bind(3,1000);let d=p.definition().unwrap();
    let q=input(&j,&d);
    let a=dir.join("journal");let b=dir.join("witness");
    let open=|fresh:bool|{
       let f=|path:&std::path::Path|OpenOptions::new().create_new(fresh).read(true).write(true).open(path).unwrap();
       let scope=JournalScope{scope_digest:plan_scope(&p).digest(),objective_digest:d.bundle_digest};
       let w=FileAnchorWitnessStore::open_numeric_slots_fixture(f(&b),scope,d.runtime.generation,fresh).unwrap();
       let spec=CellJournalPartitionV1{scope:plan_scope(&p),definition:d.clone(),source_frontier:d.bundle_digest,writer_epoch:1};
       StaticLeaseFixtureV3::prepare_redo_fixture(f(&a),w,spec,p.permutation.map(|x|x as u8),fresh).unwrap()
    };
    let g=open(true);
    let static_bytes=std::fs::read(&a).unwrap();
    assert_eq!(static_bytes.len(),40+4*16384);assert_eq!(&static_bytes[..8],b"HPTARD05");
    assert_eq!(std::fs::metadata(&b).unwrap().len(),560);
    let mut active=g.activate(q.clone()).unwrap();
    active.authorize(1,1040).unwrap();drop(active);
    let saved=std::fs::read(&a).unwrap();let witness=std::fs::read(&b).unwrap();
    for axis in 0..6{
        let mut wrong=q.clone();
        match axis{
          0=>wrong.observation[0]=4,
          1=>{wrong.monotonic_micros+=1;wrong.deadline_micros+=1;},
          2=>wrong.objective_digest=Digest32::of_bytes(b"other target"),
          3=>wrong.ndu_snapshot_digest=Digest32::of_bytes(b"other event"),
          4=>wrong.operation_id=id("other-request"),
          _=>wrong.candidates[0].allowed=false,
        }
        // Both timestamps are admissible at the exact same grant time.
        assert_eq!(wrong.deadline_micros-wrong.monotonic_micros,DEADLINE);
        assert!(wrong.monotonic_micros<=1040&&1040<wrong.deadline_micros);
        assert!(open(false).repair_redo_fixture(wrong.clone(),3,||panic!("wrong input filled H")).is_err());
        assert!(open(false).activate(wrong).is_err(),"accepted axis {axis}");
        assert_eq!(std::fs::read(&a).unwrap(),saved);assert_eq!(std::fs::read(&b).unwrap(),witness);
    }
    for ix in 2..=3 {
        let mut ok=open(false).activate(q.clone()).unwrap();ok.verify_locked().unwrap();
        let before=ok.root().unwrap();
        assert_eq!(ok.outstanding(),1);
        ok.reissue(before,1,1040+ix).unwrap();
        assert_eq!(ok.root().unwrap().sequence,ix);
        assert!(ok.reissue(before,1,1041+ix).is_err());
    }
    // Controlled local snapshot to emulate a lost witness suffix. The old
    // witness is never treated as authorization for another execution.
    let tail=std::fs::read(&b).unwrap();
    let mut one=tail.clone();
    one[112*3..].fill(0xa5);
    let old_third=std::fs::read(&a).unwrap();
    let mut e3=old_third.clone();
    e3[40+2*8192..40+3*8192].fill(0xa5);
    std::fs::write(&a,&e3).unwrap();
    assert!(open(false).repair_redo_fixture(q.clone(),3,||panic!("W already acknowledged")).is_err());
    std::fs::write(&b,&one).unwrap();
    assert!(open(false).repair_redo_fixture(q.clone(),2,||panic!("over-budget fill")).is_err());
    assert_eq!(std::fs::read(&a).unwrap(),e3);assert_eq!(std::fs::read(&b).unwrap(),one);
    assert!(open(false).activate(q.clone()).is_err());
    assert_eq!(open(false).repair_redo_fixture(q.clone(),3,||{}).unwrap(),(true,true,3,3,0));
    assert_eq!(std::fs::read(&a).unwrap(),old_third);assert_eq!(std::fs::read(&b).unwrap(),tail);
    let mut third=open(false).activate(q.clone()).unwrap();
    let root=third.root().unwrap();assert_eq!(root.sequence,3);
    assert_eq!(third.reserved_slots(),3);
    assert!(third.reissue(root,1,1045).is_err());
    third.close_unknown_fixture(root).unwrap();drop(third);
    let fenced=std::fs::read(&b).unwrap();
    let full=std::fs::read(&a).unwrap();
    let mut e4=full.clone();
    e4[40+3*8192..40+4*8192].fill(0xa5);
    std::fs::write(&a,&e4).unwrap();
    std::fs::write(&b,&tail).unwrap();
    assert_eq!(open(false).repair_redo_fixture(q.clone(),3,||{}).unwrap(),(true,true,4,3,0));
    assert_eq!(open(false).repair_redo_fixture(q.clone(),3,||{}).unwrap(),(false,false,4,3,0));
    assert_eq!(std::fs::read(&a).unwrap(),full);assert_eq!(std::fs::read(&b).unwrap(),fenced);
    let mut end=open(false).activate(q).unwrap();
    end.verify_locked().unwrap();assert_eq!(end.root().unwrap().sequence,4);
    assert_eq!(end.reserved_slots(),3);assert_eq!(end.outstanding(),0);
    assert_eq!(end.retired_predecessor_fixture(),Some(root));
    assert!(end.reissue(root,1,1050).is_err());assert!(end.authorize(1,1050).is_err());
    assert!(end.completed().is_empty());drop(end);
    assert_eq!(std::fs::metadata(&a).unwrap().len(),65576);
    assert_eq!(std::fs::metadata(&b).unwrap().len(),560);
    std::fs::remove_file(a).unwrap();std::fs::remove_file(b).unwrap();std::fs::remove_dir(dir).unwrap();
 }
}
