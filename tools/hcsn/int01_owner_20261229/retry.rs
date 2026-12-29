                let key=if g==1 && temporal(i) && (2..=3).contains(&n) {
                    let seq=queue.iter().find(|s|s.part==i && s.step==n).unwrap();
                    let planned=checked(handle.pending_inference(&part.scope)).unwrap();
                    let before=checked(handle.snapshot(&part.scope));
                    assert_eq!(planned.snapshot,before);
                    let raw_before=bytes(&f);
                    let stamp=frame_hash(&f);
                    let mut counts=std::collections::BTreeMap::new();
                    let mut rechecked=0;
                    let reads=batch.reads;
                    for (wanted,bad) in &seq.failed {
                        vm_gate::offer(bad.clone());
                        let calls=native_probe::count();
                        let denied=decide_cell(emitted,clock+2);
                        assert!(matches!(denied,Err(CellExecutionError::StateTransitionRejected)));
                        assert_eq!(vm_gate::observed(),*wanted);
                        assert_eq!(native_probe::count(),calls);
                        assert_eq!(bytes(&f),raw_before);
                        assert_eq!(checked(handle.snapshot(&part.scope)),before);
                        assert_eq!(checked(handle.pending_inference(&part.scope)).as_ref(),Some(&planned));
                        drop(handle);
                        handle=checked(owner(&f,table.clone()));
                        rechecked+=native_probe::count()-calls;
                        assert_eq!(bytes(&f),raw_before);
                        assert_eq!(checked(handle.snapshot(&part.scope)),before);
                        assert_eq!(checked(handle.pending_inference(&part.scope)).as_ref(),Some(&planned));
                        emitted=checked(crate::recover_cell_inference(
                            &part.definition,&handle,&adapter,event(part,n,x),&mut retained,clock+2,
                        ));
                        assert_eq!(bytes(&f),raw_before);
                        assert_eq!(batch.reads,reads);
                        *counts.entry(*wanted).or_insert(0_usize)+=1;
                    }
                    assert_eq!(retained.reads,seq.failed.len());
                    assert_eq!(rechecked,seq.failed.len()*(2*(n as usize-2)+i-1));
                    vm_gate::offer(seq.accepted.clone());
                    Some((stamp,counts,rechecked))
                } else {None};
                let before_native=native_probe::count();
                let step=checked(decide_cell(emitted,clock+2));
                native_probe::after_decision(before_native, temporal(i) && n>1);
                let rec=checked(commit_cell_step(&mut handle,step,clock+3));
                if let Some((stamp,counts,rechecked))=key {
                    assert_eq!(vm_gate::observed(),"ok");
                    let after=frame_hash(&f);
                    assert_ne!(stamp,after);
                    assert!(checked(handle.pending_inference(&part.scope)).is_none());
                    vm.push(json!({"step":n,"part":i,"generation":age.generation,"denials":counts,
                                   "recoveries":retained.reads,"rechecked":rechecked,
                                   "before":stamp.to_string(),"after":after.to_string(),
                                   "checkpoint":rec.checkpoint_after.to_string()}));
                }
