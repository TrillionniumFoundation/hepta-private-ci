"""Instrument a disposable test copy before a probe. Keep every existing clock and assertion."""
from pathlib import Path
from hashlib import sha256
import sys

PINS={"control.rs":"cac1d5b5436e9bc2b2755d234c1baac288b96f15d284d2a8ffc4cf84366b0cfe","client.rs":"e13456dc3678a7d0bf34614a4a69cfb430df425099ae7711b08a8e152b4b7cc6","objective_published_commit_tests.rs":"273eea771deeab05883d034091455b4eec479808c881f8e0e34c22e9f9626b3a","intelligence_published_committed_fixture.rs":"c9491acfd38b3d85246c776a88937a0e68f70cf0baea8885af593c7cebb91771","intelligence_cell_test_support.rs":"a333d2562e81a8c4bae5e2607051a54328c3990a16d17603e829f9f5d6ecfb70"}


def inject(folder,name,changes):
    p=folder/name
    raw=p.read_bytes()
    assert sha256(raw).hexdigest()==PINS[name]
    code=raw.decode()
    for a,b in changes:
        assert code.count(a)==1
        code=code.replace(a,b)
    p.write_text(code)
    print(name,sha256(code.encode()).hexdigest())


def patch(src):
    inject(src,"control.rs",[
        ("let _ = timeout(IO_TIMEOUT, serve_connection(stream, state)).await;",'''let began = std::time::Instant::now();
                let finished = timeout(IO_TIMEOUT, serve_connection(stream, state)).await;
                let kind = match finished {
                    Ok(Ok(())) => "complete",
                    Ok(Err(_)) => "error",
                    Err(_) => "timeout",
                };
                eprintln!("TRACE115 serve {} {kind}", began.elapsed().as_micros());''')])
    inject(src,"client.rs",[
        ("let count = timeout(self.timeout, reader.read_until",'''let started = std::time::Instant::now();
        let count = timeout(self.timeout, reader.read_until'''),
        ('.map_err(|_| AgentdError::Protocol("agentd control read timed out".to_string()))??;', '''
            .map_err(|_| {
                eprintln!("TRACE115 read {} timeout", started.elapsed().as_micros());
                AgentdError::Protocol("agentd control read timed out".to_string())
            })??;
        eprintln!("TRACE115 read {} {count}", started.elapsed().as_micros());'''.strip())])
    inject(src,"objective_published_commit_tests.rs",[
        ('sample::account("start");','''sample::account("start");
    let watch = std::time::Instant::now();'''),
        ("let mut run = published_committed::open(",'''eprintln!("TRACE115 open {}", watch.elapsed().as_micros());
        let mut run = published_committed::open('''),
        ("let (mut policy, writer, retained) = policy::sign_for_terminal(",'''eprintln!("TRACE115 sign {}", watch.elapsed().as_micros());
                let (mut policy, writer, retained) = policy::sign_for_terminal('''),
        ("let result = client.objective_start(submission).await;",'''eprintln!("TRACE115 request {}", watch.elapsed().as_micros());
    let result = client.objective_start(submission).await;
    eprintln!("TRACE115 response {} {}", watch.elapsed().as_micros(), result.is_ok());'''),
        ("let sink = ledger.lock().unwrap().take();",'''let sink = ledger.lock().unwrap().take();
    eprintln!("TRACE115 checkpoint {} {}", watch.elapsed().as_micros(), sink.is_some());''')])
    inject(src,"intelligence_published_committed_fixture.rs",[
        ('std::fs::create_dir(&root).expect("fresh owner directory");','''eprintln!("TRACE115 home {}", identity.home_root.is_dir());
    std::fs::create_dir(&root).expect("fresh owner directory");''')])


if __name__=="__main__":
    patch(Path(sys.argv[1]))
