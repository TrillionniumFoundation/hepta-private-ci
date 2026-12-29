                if temporal(i) {
                    let Some(CellMixedCheckpointV1::TemporalV2(trace))=cp
                        else {panic!("expected Q61 trace")};
                    let stamp=trace.monotonic_micros();
                    let tau=trace_tau(i);
                    let now=trace.trace_q61().to_vec();
                    let projected=trace.trace_q24().collect::<Vec<i64>>();
                    let previous=states[i-1].take();
                    let dt=previous.as_ref().map(|(time,_)|stamp.checked_sub(*time).unwrap());
                    let prior_words=previous.as_ref().map(|(_,v)|
                        v.iter().map(ToString::to_string).collect::<Vec<_>>());
                    let words=now.iter().map(ToString::to_string).collect::<Vec<_>>();
                    assert_eq!(now.len(),8);
                    assert_eq!(trace.digest(),rec.checkpoint_after);
                    assert_eq!(dt.is_none(),n==1);
                    for (lane,&drive) in rec.representation.drive_q24.iter().enumerate() {
                        let target=i128::from(drive)*(1_i128<<37);
                        let actual=if let Some((time,values))=&previous {
                            let elapsed=i128::from(stamp-*time);
                            let t=i128::from(tau);
                            // Fixture clocks are small enough for this independent numerator.
                            (t*values[lane]+elapsed*target)/(t+elapsed)
                        } else {target};
                        assert_eq!(now[lane],actual);
                        assert_eq!(i128::from(projected[lane]),actual/(1_i128<<37));
                    }
                    let runtime=&part.definition.runtime;
                    traces.push(json!({
                        "generation":age.generation,"index":n,"partition":i,
                        "tau_micros":tau,"monotonic_micros":stamp,"dt_micros":dt,
                        "drive_q24":rec.representation.drive_q24,
                        "prior_q61":prior_words,"trace_q61":words,"projection_q24":projected,
                        "checkpoint_before":rec.checkpoint_before.to_string(),
                        "checkpoint":rec.checkpoint_after.to_string(),
                        "normalization":runtime.normalization_digest.to_string(),
                        "config":runtime.native_config_digest.to_string()
                    }));
                    states[i-1]=Some((stamp,now));
                } else {
                    assert!(matches!(cp,Some(CellMixedCheckpointV1::Sparse(_))));
                }
