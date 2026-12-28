//! A loopback fixture adapter. Its only numerical input is the public feature
//! carried by the observed request. The native sibling owns all scoring,
//! ranking, head selection and journal operations.
use super::BASE;
use super::BYTES;
use super::N;
use super::RECOVERED;
use super::TestResult;
use super::VECTOR;
use super::digest;
use serde_json::Value;
use serde_json::json;
use std::io::Write;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::process::Stdio;
use std::sync::Mutex;

const CLI: &str = "hepta-cell-population";
const SCHEMA: &str = "hepta.native-module-route.v1";

pub(super) struct Native {
    temp: tempfile::TempDir,
    executable: PathBuf,
    expected: String,
    receipts: Mutex<Vec<Value>>,
}

impl Native {
    pub fn new() -> TestResult<Self> {
        let mut path = std::env::current_exe()?;
        assert!(path.pop());
        if path.ends_with("deps") {
            assert!(path.pop());
        }
        path.push(CLI);
        let native = Self {
            temp: tempfile::tempdir()?,
            executable: path,
            expected: std::env::var("HEPTA_B04_POPULATION_SHA256")?,
            receipts: Mutex::new(Vec::new()),
        };
        native.verify()?;
        eprintln!("B04_POPULATION verified_sha256={}", native.expected);
        Ok(native)
    }

    fn verify(&self) -> TestResult<()> {
        assert!(self.executable.canonicalize()? == self.executable);
        assert!(std::fs::symlink_metadata(&self.executable)?.is_file());
        assert_eq!(digest(&std::fs::read(&self.executable)?), self.expected);
        Ok(())
    }

    fn call(&self, request: &str, command: Value, frames: usize) -> TestResult<Value> {
        self.verify()?;
        let root = self.temp.path();
        let journal = root.join("population.jsonl");
        let op = command["operation"].as_str().ok_or("missing operation")?;
        let bytes = serde_json::to_vec(&json!({
            "schema": SCHEMA,
            "context": {"principal_id":"local-public-route","scope_id":"public-module-observation"},
            "request_id":request, "command":command
        }))?;
        let mut child = Command::new(&self.executable)
            .arg("--journal")
            .arg(&journal)
            .arg("--module-route")
            .env_clear()
            .env("HOME", root)
            .env("TMPDIR", root)
            .current_dir(root)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .spawn()?;
        assert_ne!(child.id(), std::process::id());
        let sent = child
            .stdin
            .take()
            .ok_or("missing CLI pipe")?
            .write_all(&bytes);
        let out = child.wait_with_output()?;
        sent?;
        assert!(out.status.success() && out.stderr.is_empty());
        self.verify()?;
        let reply: Value = serde_json::from_slice(&out.stdout)?;
        assert_eq!(reply["ok"], true);
        assert_eq!(reply["profile"], "native-q24-affine-reference.v1");
        assert_eq!(reply["grants_authority"], false);
        let result = &reply["result"];
        assert_eq!(result["schema"], SCHEMA);
        let parts = result["parts"].as_array().ok_or("missing parts")?;
        assert_eq!(parts.len(), 4);
        for (index, part) in parts.iter().enumerate() {
            assert_eq!(part["session"]["selection"], result["selection"]);
            assert_eq!(part["session"]["request_id"], format!("{request}-{index}"));
        }
        let durable = std::fs::read(&journal)?;
        assert_eq!(durable.iter().filter(|x| **x == b'\n').count(), frames);
        eprintln!(
            "B04_POPULATION request={request} op={op} frames={frames} journal={} reply={} selection={} class={}",
            digest(&durable),
            digest(&out.stdout),
            result["selection"]["selection_digest"]
                .as_str()
                .ok_or("missing selection")?,
            result["choice"].as_str().ok_or("missing module")?
        );
        Ok(result.clone())
    }

    fn reopen(&self, name: &str, prior: &Value, frames: usize) -> TestResult<()> {
        let command =
            json!({"operation":"reopen","selection_digest":prior["selection"]["selection_digest"]});
        let seen = self.call(name, command, frames)?;
        assert!(seen == *prior, "retained native reply changed");
        Ok(())
    }

    pub fn observe(
        &self,
        index: usize,
        root: &Path,
        parent: &[u8],
        vector: &[u8],
    ) -> TestResult<&'static str> {
        assert_eq!(digest(vector), VECTOR);
        assert_eq!(parent.len(), BYTES);
        assert_eq!(digest(parent), BASE);
        let x: Vec<_> = vector.iter().map(|&v| i8::from_le_bytes([v])).collect();
        let mut prior = self.receipts.lock().map_err(|_| "native receipt state")?;
        let current = match index {
            0 => {
                assert!(prior.is_empty());
                let dir = tempfile::tempdir_in(self.temp.path())?;
                let mut converted = Vec::with_capacity(BYTES);
                for feature in 0..N {
                    for column in 0..3 {
                        let offset = 2 * (column * N + feature);
                        converted.extend_from_slice(&parent[offset..offset + 2]);
                    }
                }
                std::fs::write(dir.path().join("current.i16le"), &converted)?;
                let command = json!({"operation":"install_and_evaluate","operation_id":"public-parent",
                    "expected_selection":null,"model_directory":dir.path().canonicalize()?,
                    "matrix_sha256":digest(&converted),"input_i8":x});
                let first = self.call("first", command, 5)?;
                dir.close()?;
                first
            }
            1 => {
                assert_eq!(prior.len(), 1);
                self.reopen("first", &prior[0], 5)?;
                let command = json!({"operation":"install_and_evaluate","operation_id":"public-recovered",
                    "expected_selection":prior[0]["selection"]["selection_digest"],
                    "model_directory":root,"matrix_sha256":RECOVERED,"input_i8":x});
                let next = self.call("next", command, 10)?;
                assert_ne!(next["selection"], prior[0]["selection"]);
                assert_ne!(next["choice"], prior[0]["choice"]);
                self.reopen("first", &prior[0], 10)?;
                self.reopen("next", &next, 10)?;
                next
            }
            3 => {
                assert_eq!(prior.len(), 2);
                let command = json!({"operation":"evaluate_current",
                    "selection_digest":prior[1]["selection"]["selection_digest"],"input_i8":x});
                let fresh = self.call("fresh", command, 14)?;
                assert_eq!(fresh["selection"], prior[1]["selection"]);
                assert_eq!(fresh["choice"], prior[1]["choice"]);
                self.reopen("fresh", &fresh, 14)?;
                fresh
            }
            _ => return Err("unexpected native request".into()),
        };
        let label = match current["choice"].as_str() {
            Some("M00") => "M00",
            Some("M04") => "M04",
            Some("M10") => "M10",
            _ => return Err("unknown native route".into()),
        };
        prior.push(current);
        Ok(label)
    }
}
