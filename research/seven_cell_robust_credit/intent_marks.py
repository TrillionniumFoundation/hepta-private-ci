"""Create a separate instrumented test. Restore the pinned input byte for byte by removing the insertions."""
import hashlib
from pathlib import Path
import sys

SOURCE="855137cba572d276db36afbaaace659a979b4a34ae68ede2a9435c33ed876598"
PRELUDE="""    let monitor_start = std::time::Instant::now();
    let membership = std::fs::read_to_string("/proc/self/cgroup")?;
    let path = membership.trim().strip_prefix("0::/").ok_or("cgroup v2")?;
    let counter = Path::new("/sys/fs/cgroup").join(path).join("cpu.stat");
    let mut readings: Vec<(&str, u128, u64)> = Vec::with_capacity(128);
    let mut measure = |phase: &'static str| -> TestResult<()> {
        let text = std::fs::read_to_string(&counter)?;
        let ticks = text.lines().find_map(|s| s.strip_prefix("usage_usec ")).ok_or("usage")?;
        readings.push((phase, monitor_start.elapsed().as_nanos(), ticks.parse()?));
        Ok(())
    };
    measure("start")?;
"""
POST="""    measure("shutdown")?;
    if let Some(dir) = root {
        let mut stream = std::fs::File::create_new(dir.join("timing"))?;
        for (phase, wall, cpu) in readings {
            writeln!(stream, "{phase} {wall} {cpu}")?;
        }
        stream.sync_all()?;
    }
"""
POINTS=[
    ("    let raw = match root {",PRELUDE),
    ("    let mut control = DurableInferenceControl::open", '    measure("boot")?;\n'),
    ("    for index in 0..=rows.len()", '    measure("open")?;\n'),
    ("        let physical = responses::mount_sse_once", '        measure("admit")?;\n'),
    ("        let result = host", '        measure("prepare")?;\n'),
    ("        assert_eq!(physical.requests()", '        measure("execute")?;\n'),
    ("        let journal = host.records()", '        measure("confirm")?;\n'),
    ("        assert_eq!(journal.len()", '        measure("ledger")?;\n'),
    ("    }\n    host.shutdown().await;", '        measure("check")?;\n'),
    ("    Ok(())\n}\n\n#[tokio::test",POST),
]


def build(path,output):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=SOURCE:
        raise ValueError("original")
    program=raw.decode()
    for tag,text in POINTS:
        if program.count(tag)!=1:
            raise ValueError(tag)
        program=program.replace(tag,text+tag)
    replay=program
    for _,text in reversed(POINTS):
        if replay.count(text)!=1:
            raise ValueError("insertion")
        replay=replay.replace(text,"")
    if replay.encode()!=raw:
        raise ValueError("round trip")
    with output.open("xb") as f:
        f.write(program.encode())
    return hashlib.sha256(output.read_bytes()).hexdigest()


if __name__=="__main__":
    print(build(*map(Path,sys.argv[1:])))
