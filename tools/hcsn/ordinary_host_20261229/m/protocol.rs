/// Both model generations run in the same CPU-only worker. The serving code
/// receives only the actual numerical request and its model identity.
struct Stem {
    child: std::process::Child,
    input: std::process::ChildStdin,
    output: std::io::BufReader<std::process::ChildStdout>,
}

impl Drop for Stem {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

impl Stem {
    fn start() -> TestResult<Self> {
        use std::process::{Command, Stdio};
        let root = std::path::PathBuf::from(std::env::var_os("INT02_CASE_DIR").ok_or("absent fixture")?);
        let python = std::env::var_os("INT02_NUMERIC_LIB").ok_or("missing numerical runtime")?;
        let mut child = Command::new("/usr/bin/python3.12")
            .args(["-B", "-S", "model.py"])
            .current_dir(&root)
            .env_clear()
            .env("HOME", &root)
            .env("TMPDIR", &root)
            .env("PYTHONPATH", python)
            .env("PYTHONNOUSERSITE", "1")
            .env("PYTHONDONTWRITEBYTECODE", "1")
            .env("OPENBLAS_NUM_THREADS", "1")
            .env("OMP_NUM_THREADS", "1")
            .env("MKL_NUM_THREADS", "1")
            .env("CUDA_VISIBLE_DEVICES", "")
            .env("RAYON_NUM_THREADS", "1")
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit())
            .spawn()?;
        let input = child.stdin.take().ok_or("missing input pipe")?;
        let output = std::io::BufReader::new(child.stdout.take().ok_or("missing output pipe")?);
        let mut worker = Self { child, input, output };
        if worker.read()? != "READY" { return Err("unexpected initialization".into()); }
        Ok(worker)
    }

    fn read(&mut self) -> TestResult<String> {
        use std::io::{BufRead, Read};
        let mut text = String::new();
        (&mut self.output).take(4096).read_line(&mut text)?;
        if !text.ends_with('\n') || text.len() >= 4096 { return Err("incomplete worker frame".into()); }
        text.pop();
        Ok(text)
    }

    fn step(&mut self, line: &str) -> TestResult<String> {
        use std::io::Write;
        if line.contains('\n') || line.len()>=4095 { return Err("bad request length".into()); }
        writeln!(self.input, "{line}")?;
        self.input.flush()?;
        self.read()
    }

    fn finish(&mut self) -> TestResult<()> {
        if self.step("CLOSE")? != "DONE" || !self.child.wait()?.success() {
            return Err("numerical process did not finish".into());
        }
        Ok(())
    }
}

fn fixture(index: usize) -> TestResult<(String, String)> {
    let root = std::path::PathBuf::from(std::env::var_os("INT02_CASE_DIR").ok_or("absent fixture")?);
    let value: serde_json::Value = serde_json::from_slice(&std::fs::read(root.join("reference.json"))?)?;
    let row = &value["rows"][index];
    Ok((row["prompt"].as_str().ok_or("missing prompt")?.to_owned(),
        row["record"].as_str().ok_or("missing reference")?.to_owned()))
}

fn select_input(req: &wiremock::Request) -> Option<String> {
    if req.body.len() > 2 * 1024 * 1024 || req.headers.get("content-encoding").is_some() {
        return None;
    }
    let json: serde_json::Value = serde_json::from_slice(&req.body).ok()?;
    let mut selected = None;
    for item in json.get("input")?.as_array()? {
        if item.get("role").and_then(|v| v.as_str()) != Some("user") { continue; }
        for block in item.get("content")?.as_array()? {
            let Some(text) = block.get("text").and_then(|v| v.as_str()) else { continue; };
            if !text.starts_with("HCSN ") { continue; }
            if selected.is_some() { return None; }
            selected = Some(text.to_owned());
        }
    }
    selected
}

struct LocalResponse {
    calls: Arc<std::sync::atomic::AtomicUsize>,
    prompt: String,
    worker: Arc<std::sync::Mutex<Stem>>,
}

impl wiremock::Respond for LocalResponse {
    fn respond(&self, req: &wiremock::Request) -> wiremock::ResponseTemplate {
        let Some(text) = select_input(req) else {
            return wiremock::ResponseTemplate::new(422);
        };
        if text != self.prompt || self.calls.fetch_add(1, Ordering::SeqCst) != 0 {
            return wiremock::ResponseTemplate::new(409);
        }
        let answer = self.worker.lock().expect("numeric worker lock").step(&text).expect("actual numerical result");
        let label = "physical";
        responses::sse_response(responses::sse(vec![
            responses::ev_response_created(label),
            responses::ev_message_item_added(label, ""),
            responses::ev_output_text_delta(&answer),
            responses::ev_assistant_message(label, &answer),
            responses::ev_completed(label),
        ]))
    }
}

#[tokio::test(flavor="current_thread")]
async fn int02_hcsn_generations() -> TestResult<()> {
    tokio::task::LocalSet::new().run_until(paired()).await
}
