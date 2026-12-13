//! Test-only, bidirectional worker. Line messages carry numeric features.
use std::io::Write;
pub(super) struct KernelWorker {
    pub(super) child: std::process::Child,
    tx: std::process::ChildStdin,
    rx: std::io::BufReader<std::process::ChildStdout>,
}

impl KernelWorker {
    pub(super) fn new() -> Self {
        use std::process::Stdio;
        let mut child = std::process::Command::new("python3")
            .args(["-I", "-u", "-B"])
            .arg(
                std::env::var_os("HEPTA_R9_WORKER").expect("explicit offline qualification worker"),
            )
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .spawn()
            .expect("worker protocol");
        Self {
            tx: child.stdin.take().expect("worker protocol"),
            rx: std::io::BufReader::new(child.stdout.take().expect("worker protocol")),
            child,
        }
    }

    pub(super) fn call<const N: usize>(&mut self, op: &str, args: &[i64]) -> [i64; N] {
        use std::io::BufRead;
        let mut payload = op.to_string();
        for v in args {
            payload.push(' ');
            payload.push_str(&v.to_string());
        }
        writeln!(self.tx, "{payload}").expect("worker protocol");
        self.tx.flush().expect("worker protocol");
        let mut reply = String::new();
        self.rx.read_line(&mut reply).expect("worker protocol");
        reply
            .split_whitespace()
            .map(|v| v.parse::<i64>().expect("worker protocol"))
            .collect::<Vec<_>>()
            .try_into()
            .expect("exact arity")
    }
}

impl Drop for KernelWorker {
    fn drop(&mut self) {
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}
