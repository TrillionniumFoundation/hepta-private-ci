                let mut retained=Retained::default();
                let mut emitted=if g==1 && temporal(i) && n==3 {
                    // This partition receives its share of a fresh batch prepared by scope 0.
                    let row=record(batch.read(&part.definition.runtime,n,x));
                    let reads=batch.reads;
                    let stamp=frame_hash(&f);
                    assert!(checked(handle.pending_inference(&part.scope)).is_none());
                    let snapshot=checked(handle.snapshot(&part.scope));
                    drop(handle);
                    launch(json!({"part":i,"parent":parent.to_string(),"record":row,"start":age.start_state,
                                  "directory":f.0.file_name().unwrap().to_str().unwrap(),"before":stamp.to_string()}));
                    let persisted=bytes(&f);
                    let reopened=native_probe::count();
                    handle=checked(owner(&f,table.clone()));
                    let scans=native_probe::count()-reopened;
                    assert_eq!(scans,i+1);
                    let evidence:Value=checked(serde_json::from_slice(&checked(std::fs::read(f.0.join(format!("exit-{i}"))))));
                    let anchor=frame_hash(&f);
                    assert_ne!(anchor,stamp);
                    assert_eq!(anchor.to_string(),evidence["anchor"].as_str().unwrap());
                    let pending=checked(handle.pending_inference(&part.scope)).unwrap();
                    assert_eq!(pending.snapshot,snapshot);
                    assert_eq!(pending.host_queue_age_micros,Some(0));
                    let filepath=f.0.join(format!("reply-{i}"));
                    let data=checked(std::fs::read(&filepath));
                    let saved:Value=checked(serde_json::from_slice(&data));
                    assert_eq!(saved["row"],row);
                    assert_eq!(Digest32::of_bytes(&data).to_string(),evidence["record"].as_str().unwrap());
                    let mut changed=saved.clone();
                    changed["row"]["scores_q24"][7]=json!(row["scores_q24"][7].as_i64().unwrap()^1);
                    let altered=f.0.join(format!("altered-{i}"));
                    let partial=f.0.join(format!("partial-{i}"));
                    save(&altered,&checked(serde_json::to_vec(&changed)));
                    save(&partial,&data[..data.len()-1]);
                    let mut port=Disk{path:filepath.clone(),cfg:&part.definition.runtime,retained:&mut retained,reads:0};
                    let mut failures=vec!["missing","partial","altered","input"];
                    if i==2 {failures.push("different_scope")}
                    for kind in &failures {
                        let mut source=event(part,n,x);
                        let before_reads=port.reads;
                        port.path=match *kind {
                            "missing"=>f.0.join("absent"),
                            "partial"=>partial.clone(),
                            "altered"=>altered.clone(),
                            "input"=>{ source.observation[0]^=1; filepath.clone() },
                            "different_scope"=>f.0.join("reply-1"),
                            _=>unreachable!(),
                        };
                        let trial=crate::recover_cell_inference(&part.definition,&handle,&adapter,source,&mut port,clock+2);
                        match *kind {
                            "missing"=>assert!(matches!(trial,Err(CellExecutionError::InferencePending))),
                            "input"=>assert!(matches!(trial,Err(CellExecutionError::OperationConflict))),
                            _=>assert!(matches!(trial,Err(CellExecutionError::Backend(NeuronModelError::Rejected)))),
                        }
                        assert_eq!(port.reads,before_reads+usize::from(*kind!="input"));
                        assert!(port.retained.result.is_none());
                        assert_eq!(bytes(&f),persisted);
                        assert_eq!(checked(handle.snapshot(&part.scope)),snapshot);
                        assert_eq!(checked(handle.pending_inference(&part.scope)).unwrap(),pending);
                    }
                    port.path=filepath.clone();
                    let ok=checked(crate::recover_cell_inference(
                        &part.definition,&handle,&adapter,event(part,n,x),&mut port,clock+2));
                    assert_eq!(port.reads,failures.len());
                    assert_eq!(checked(std::fs::read(&filepath)),data);
                    assert_eq!(bytes(&f),persisted);
                    assert_eq!(batch.reads,reads);
                    cold.push(json!({"part":i,"step":n,"code":73,"saved":saved,"evidence":evidence,
                         "before":stamp.to_string(),"reads":port.reads,"failures":failures,"rechecked":scans}));
                    ok
                } else {
                    let prepared=checked(prepare_cell_step(
                        &part.definition,&handle,&adapter,event(part,n,x),clock,
                    ));
                    let mut control=Control {
                        retained:&mut retained,
                        batch:&mut batch,cfg:&part.definition.runtime,step:n,input:x,used:false,
                    };
                    let result=checked(infer_cell(prepared,&mut handle,&mut control,clock+1));
                    assert!(control.used);
                    result
                };
