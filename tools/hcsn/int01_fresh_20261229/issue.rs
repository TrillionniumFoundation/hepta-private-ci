fn replies(size:&str,i:usize,n:u64,snapshot:&crate::CellOwnerSnapshotV1<Bound>,row:&Record)
    -> (Sequence,Value) {
    let scale=match size {"0.1B"=>0,"0.5B"=>1,"1B"=>2,_=>panic!("unknown scale")};
    let Some(CellMixedCheckpointV1::TemporalV2(trace))=snapshot.checkpoint.as_ref()
        else {panic!("missing previous temporal checkpoint")};
    let dt=n*1000-trace.monotonic_micros();
    assert_eq!(row.index,n);
    assert_eq!(trace.trace_q61().len(),8);
    let mut request=Vec::with_capacity(320);
    for (old,drive) in trace.trace_q61().iter().zip(&row.scores_q24[..8]) {
        request.extend_from_slice(&old.to_be_bytes());
        request.extend_from_slice(&drive.to_be_bytes());
        request.extend_from_slice(&trace_tau(i).to_be_bytes());
        request.extend_from_slice(&dt.to_be_bytes());
    }
    assert_eq!(request.len(),320);
    let mut process=checked(Command::new("python3").args(["-I","-B","../issue.py"])
        .arg(scale.to_string()).arg(i.to_string()).arg(n.to_string())
        .stdin(Stdio::piped()).stdout(Stdio::piped()).stderr(Stdio::piped()).spawn());
    checked(process.stdin.take().unwrap().write_all(&request));
    let observed=checked(process.wait_with_output());
    assert!(observed.status.success() && observed.stderr.is_empty(),"VM suite exited {:?} {}",
            observed.status.code(),String::from_utf8_lossy(&observed.stderr));
    let (detail,data)=observed.stdout.split_at(32);
    let evidence=json!({"wire":Digest32::of_bytes(data).to_string(),
                        "request":Digest32::of_bytes(&request).to_string(),
                        "events":Digest32::from_array(detail.try_into().unwrap()).to_string()});
    let mut wire=data;
