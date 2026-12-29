    let (path, recovery) = match reply {
        Ok(SharedTerminalRuntimeReplyV1::Append(receipt)) => (
            CommitPath::Normal,
            SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(*receipt),
        ),
        Ok(_) => return stored(&record, "unexpected append reply"),
        Err(error) => {
            let path = match &error {
                codex_hepta_agentd::SharedTerminalRuntimeErrorV1::AdmissionChanged { .. } => {
                    CommitPath::PostcheckFailed
                }
                _ => CommitPath::Recovered,
            };
            match error.recovery() {
                Some(value @ (SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(_)
                    | SharedTerminalRuntimeRecoveryV1::LedgerCommittedUnacknowledged(_))) => {
                    (path, value)
                }
                _ => return stored(&record, &error.to_string()),
            }
        }
    };
    let witnessed = matches!(&recovery, SharedTerminalRuntimeRecoveryV1::LedgerAcknowledged(_));
    let stage = append_stage(path, witnessed);
    *trace = NativeAppendTraceV1 {
        stage,
        observation: after_checks(stage, candidate),
    };
