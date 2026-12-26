"""Emit two instrumented Rust modules in an empty directory, for the isolated research build only."""
from hashlib import sha256
from pathlib import Path
import json
import sys

PINS={"native_app_server.rs":"219cf3c44c0787383509233057f479be66bc848bdb6ecaf1a68c7ac74319b795",
      "native_terminal_learning.rs":"1a742055dbbc56e3818c1a2cf68cfe4a0e897b6b837e08dfc75959e28181a89a"}
CLOCK="""

fn diagnostic_stamp(stage: &str) {
    use std::io::Write as _;
    static T0: std::sync::OnceLock<std::time::Instant> = std::sync::OnceLock::new();
    let Some(folder) = std::env::var_os("HEPTA_TEST_INTENT_FOLDER") else {
        return;
    };
    let now = T0.get_or_init(std::time::Instant::now).elapsed().as_nanos();
    let entry = std::fs::read_to_string("/proc/self/cgroup").expect("cgroup v2");
    let suffix = entry.trim().strip_prefix("0::/").expect("member path");
    let counter = std::path::Path::new("/sys/fs/cgroup").join(suffix).join("cpu.stat");
    let raw = std::fs::read_to_string(counter).expect("cpu counter");
    let us = raw.lines().find_map(|s| s.strip_prefix("usage_usec ")).expect("usage");
    let file = std::path::Path::new(&folder).join("driver-times");
    let mut sink = std::fs::OpenOptions::new().create(true).append(true).open(file).expect("mark");
    writeln!(sink, "{stage} {now} {us}").expect("duration");
}
"""
POINTS=[
    ("begin","let request_id = request.admission.request_id.clone();"),
    ("reserve","if prompt.is_empty() || prompt.len() > MAX_PROMPT_BYTES {"),
    ("owner","let mut client = timeout("),
    ("connect","let started: ThreadStartResponse = timeout("),
    ("thread","if started.model != self.config.model {"),
    ("revalidate","let turn_params = TurnStartParams {"),
    ("authorize","let post_health = match owner.health().await {"),
    ("fence","let send_budget = match remaining_before(adapter_intent.deadline_ms, monotonic_deadline) {"),
    ("turn","let turn = match response {"),
    ("binding","let wall_now_ms = unix_time_ms()?;"),
    ("observe","if let Err(reason) = &result {"),
    ("close","// Even if select! saw Completed before a ready health tick, verify"),
    ("terminal","// Only a fresh terminal from this physical call can be published."),
    ("settle","let capture = self"),
    ("prepare","let signed = tokio::select! {"),
    ("attest","let attempt = Box::new(NativeTerminalCaptureAttemptV1 {"),
    ("commit","Ok(NativeLearningRunOutputV1 { output, capture })"),
]


def build(src,out):
    out.mkdir(mode=0o700)
    report={}
    for name,digest in PINS.items():
        raw=(src/name).read_bytes()
        if sha256(raw).hexdigest()!=digest:
            raise ValueError("source image")
        driver=name=="native_app_server.rs"
        data=raw.decode()
        begin=data.index("    async fn run_once(" if driver else "    pub async fn run_intelligence_with_learning(")
        head,body=data[:begin],data[begin:]
        inserts=[]
        for i,(label,marker) in enumerate(POINTS):
            if (1<=i<=12)!=driver:
                continue
            offset=body.index(marker)
            pos=body.rindex("\n",0,offset)+1
            if body[pos:offset].strip():
                raise ValueError(marker)
            probe=body[pos:offset]+("" if driver else "super::")+'diagnostic_stamp("'+label+'");\n'
            body=body[:pos]+probe+body[pos:]
            inserts.append(probe)
        recovered=body
        for probe in inserts:
            if recovered.count(probe)!=1:
                raise ValueError("ambiguous insertion")
            recovered=recovered.replace(probe,"")
        if (head+recovered).encode()!=raw:
            raise ValueError("restore")
        new=(head+body+(CLOCK if driver else "")).encode()
        with (out/name).open("xb") as file:
            file.write(new)
        report[name]=sha256(new).hexdigest()
    return report


if __name__=="__main__":
    print(json.dumps(build(*map(Path,sys.argv[1:])),sort_keys=True))
