//! One fixed public mechanism; no file inputs, threads, subprocesses or network.
mod checked_ratio;
mod event_filter;
mod independent_oracle;
mod mechanism;
use checked_ratio::quote;
use checked_ratio::Check;
use std::time::Duration;
use std::time::Instant;
fn main() {
    let start = Instant::now();
    let mut work = mechanism::Work::default();
    let budget = || -> Check<()> {
        if start.elapsed() > Duration::from_secs(8) {
            Err("8-second cooperative body wall cap".to_owned())
        } else {
            Ok(())
        }
    };
    if std::env::args().collect::<Vec<_>>().len() != 2
        || std::env::args().nth(1).as_deref() != Some("--run-once")
    {
        eprintln!("exact --run-once invocation required");
        std::process::exit(2);
    }
    eprintln!("{{\"stage\":\"PUBLIC_MECHANISM_START\",\"private_inputs\":0}}");
    match mechanism::run(&mut work, &budget) {
        Ok(result) => {
            eprintln!(
                "{{\"stage\":\"PUBLIC_MECHANISM_COMPLETE\",\"wall_elapsed_ns\":{},\"work\":{}}}",
                start.elapsed().as_nanos(),
                work.json()
            );
            println!("{}", result);
        }
        Err(error) => {
            println!("{{\"schema\":\"hepta-first-hit-memory-rust-mechanism-v1\",\"status\":\"FAILED\",\"error\":{},\"work\":{}}}",
                     quote(&error),work.json());
            eprintln!(
                "{{\"stage\":\"PUBLIC_MECHANISM_FAILED\",\"wall_elapsed_ns\":{}}}",
                start.elapsed().as_nanos()
            );
            std::process::exit(1);
        }
    }
}
