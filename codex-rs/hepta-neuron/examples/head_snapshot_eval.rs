//! Execute one immutable native head from a bounded JSON request, without fitting.
#[path = "support/head_snapshot.rs"]
mod support;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(1);
    let path = args.next();
    if args.next().is_some() {
        return Err("usage: head_snapshot_eval [request.json]".into());
    }
    let output = match path {
        Some(path) => support::run_file(std::path::Path::new(&path))?,
        None => support::run(std::io::stdin().lock())?,
    };
    println!("{}", serde_json::to_string(&output)?);
    Ok(())
}
