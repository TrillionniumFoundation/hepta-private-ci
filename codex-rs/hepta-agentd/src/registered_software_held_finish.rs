//! Synchronous original-process supervision after the short dispatch fence.
//! Returned status/bytes survive every later current, decode and archive error.
use super::*;
use std::io::{Read,Seek,SeekFrom};
use std::os::unix::process::ExitStatusExt;

pub(crate) struct CapturedHeldRegisteredProgramV1 {
    report:serde_json::Value,stdout:SemanticPredictionResultV1<Vec<u8>>,stderr:SemanticPredictionResultV1<Vec<u8>>,
    terminal:SemanticPredictionResultV1<Vec<u8>>,observation:SemanticPredictionResultV1<RegisteredSoftwareActionObservationV1>,
    archives:Vec<(&'static str,SemanticPredictionResultV1<()>)>,
}
impl CapturedHeldRegisteredProgramV1 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    pub(crate) fn original_observation(&self) -> SemanticPredictionResultV1<&RegisteredSoftwareActionObservationV1> {
        self.observation.as_ref().map_err(|error|format!("original held observation unavailable: {error}").into())
    }
    pub(crate) fn checked_original(&self) -> SemanticPredictionResultV1<&RegisteredSoftwareActionObservationV1> {
        for (name,result) in &self.archives {result.as_ref().map_err(|error|format!("original {name} archive unavailable: {error}"))?;}
        if self.report["original_refusal"].is_string() || self.report["cleanup"]["group_absence_observed"]!=true {
            return Err("original held execution is UNKNOWN, never retry".into());
        }
        self.original_observation()
    }
    /// Full captured bytes including failed transports. This description never
    /// grants source/ModelUse/FinalUse or recovers a process by re-execution.
    pub(crate) fn original_bytes(&self) -> SemanticPredictionResultV1<Vec<u8>> {
        Ok(serde_json::to_vec(&serde_json::json!({"schema":"hepta.original-held-program-captured-bytes.v1","report":self.report,
            "stdout":self.stdout.as_ref().ok(),"stderr":self.stderr.as_ref().ok(),"terminal":self.terminal.as_ref().ok(),
            "stdout_error":self.stdout.as_ref().err().map(ToString::to_string),
            "stderr_error":self.stderr.as_ref().err().map(ToString::to_string),
            "terminal_error":self.terminal.as_ref().err().map(ToString::to_string)}))?)
    }
}

fn original_output(file:&mut File,bound:u64) -> SemanticPredictionResultV1<Vec<u8>> {
    let metadata=file.metadata()?;
    if !metadata.is_file() || metadata.len()>bound {return Err("original held output exceeds bound".into());}
    file.seek(SeekFrom::Start(0))?;let mut raw=Vec::new();file.take(bound+1).read_to_end(&mut raw)?;
    if raw.len() as u64>bound {return Err("original held output grew beyond bound".into());}Ok(raw)
}

impl HeldRegisteredSoftwareV1 {
    /// No source, Registry or FinalUse mutex is acquired here. The caller waits
    /// synchronously inside its live source scope, after the release fence has
    /// returned, and retains those enclosing source postchecks independently.
    pub(crate) fn finish(mut self) -> CapturedHeldRegisteredProgramV1 {
        let pid=self.child.as_ref().map(Child::id);
        let supervised=(|| -> SemanticPredictionResultV1<()> {
            self.prepared.as_ref().map_err(|error|format!("held preparation failed: {error}"))?;
            self.release.as_ref().ok_or("actual FinalUse release never occurred")?.checked()?;
            loop {
                // WNOWAIT observes the original exit without releasing the PID.
                let exited=self.probe_unreaped()?;
                if self.started.elapsed()>=self.maximum_elapsed {return Err("original held execution deadline".into());}
                if self.stdout.metadata()?.len()>256*1024 || self.stderr.metadata()?.len()>64*1024 {
                    return Err("original held output limit".into());
                }
                if exited {break;}
                std::thread::sleep(Duration::from_millis(10));
            }Ok(())
        })();
        let mut refusal=supervised.as_ref().err().map(ToString::to_string);
        // Cleanup includes wait acknowledgement and may exceed the nominal
        // actor budget. Its real cost is reported, never a new execution lease.
        let (status,cleanup)=self.terminate_and_reap();
        if status.is_none() || cleanup["group_absence_observed"]!=true || !cleanup["group_signal"]["Err"].is_null() {
            refusal.get_or_insert_with(||"original process-group cleanup is unconfirmed".into());
        }
        let stdout=original_output(&mut self.stdout,512*1024);let stderr=original_output(&mut self.stderr,128*1024);
        let completed=(|| -> SemanticPredictionResultV1<u64> {
            Ok(u64::try_from(std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH)?.as_millis())?)
        })();
        let terminal=(|| -> SemanticPredictionResultV1<Vec<u8>> {
            let output=stdout.as_ref().map_err(|error|format!("original stdout: {error}"))?;
            let errors=stderr.as_ref().map_err(|error|format!("original stderr: {error}"))?;
            let release=self.release.as_ref().ok_or("original FinalUse witness absent")?;
            let witness=serde_json::to_vec(&release.witness)?;
            let grant=read_bounded(&self.path.join("signed-grant.json"),64*1024)?;
            let receipt=TerminalReceipt {schema:"hepta.agentd.registered-program-terminal.v1".into(),
                request_digest:Digest32::of_bytes(&public_canonical_bytes(&serde_json::to_value(&self.request)?)?).to_string(),
                stdout_digest:Digest32::of_bytes(output).to_string(),stderr_digest:Digest32::of_bytes(errors).to_string(),
                witness_digest:Digest32::of_bytes(&witness).to_string(),grant_digest:Digest32::of_bytes(&grant).to_string(),
                exit_code:status.and_then(|value|value.code()),elapsed_nanos:self.started.elapsed().as_nanos(),
                completed_unix_ms:*completed.as_ref().map_err(|error|format!("original completion clock: {error}"))?,
                interrupted:refusal.is_some()};
            Ok(serde_json::to_vec(&receipt)?)
        })();
        let mut archives:Vec<(&'static str,SemanticPredictionResultV1<()>)>=Vec::new();
        archives.push(("output-fsync",(self.stdout.sync_all().and_then(|()|self.stderr.sync_all())).map_err(Into::into)));
        let witness_archive=(|| -> SemanticPredictionResultV1<()> {
            let release=self.release.as_ref().ok_or("no actual dispatch witness")?;
            write_new(&self.path.join("final-use-witness.json"),&serde_json::to_vec(&release.witness)?)?;Ok(())
        })();archives.push(("final-use-witness",witness_archive));
        let terminal_archive=(|| -> SemanticPredictionResultV1<()> {
            let raw=terminal.as_ref().map_err(|error|format!("original terminal unavailable: {error}"))?;
            write_new(&self.path.join("terminal.json"),raw)?;File::open(&self.path)?.sync_all()?;Ok(())
        })();archives.push(("terminal",terminal_archive));
        let observation=observe_terminal(&self.path,&self.request,self.basis);
        let mut report=serde_json::json!({"schema":"hepta.original-held-registered-program-completion.v1",
            "pid":pid,"preparation":self.preparation_report(),"original_exit_code":status.and_then(|value|value.code()),
            "original_signal":status.and_then(|value|value.signal()),"cleanup":cleanup,"original_refusal":refusal,
            "stdout_bytes":stdout.as_ref().ok().map(Vec::len),"stdout_error":stdout.as_ref().err().map(ToString::to_string),
            "stderr_bytes":stderr.as_ref().ok().map(Vec::len),"stderr_error":stderr.as_ref().err().map(ToString::to_string),
            "original_terminal_bytes":terminal.as_ref().ok(),"terminal_error":terminal.as_ref().err().map(ToString::to_string),
            "original_observation_sha256":observation.as_ref().ok().map(|value|value.source_digest().to_string()),
            "observation_error":observation.as_ref().err().map(ToString::to_string),
            "archive_errors":archives.iter().map(|(name,result)|(name,result.as_ref().err().map(ToString::to_string))).collect::<BTreeMap<_,_>>(),
            "elapsed_before_completion_archive_nanos":self.started.elapsed().as_nanos(),"automatic_retry":false,
            "qualification":false,"adoption":"NO_ADOPTION"});
        let completion=(|| -> SemanticPredictionResultV1<()> {
            write_new(&self.path.join("HELD-COMPLETION.json"),&serde_json::to_vec(&report)?)?;File::open(&self.path)?.sync_all()?;Ok(())
        })();
        report["completion_archive_error"]=serde_json::json!(completion.as_ref().err().map(ToString::to_string));
        report["actual_total_elapsed_nanos"]=serde_json::json!(self.started.elapsed().as_nanos());
        archives.push(("held-completion",completion));
        CapturedHeldRegisteredProgramV1 {report,stdout,stderr,terminal,observation,archives}
    }
}
