//! Bounded native Q24 reference consumer: one JSON command per process.
//!
//! Usage: hepta-cell-population --journal PATH < command.json
//! Use --journal PATH --module-route for the explicit local module classifier.
//! Use --module-route-atomic with v2 input for a single local admission frame.
//! Commands install a complete operator-selected cohort, open a request, inspect
//! its immutable pin, or evaluate a retained native head. Installation is not
//! learning qualification. Context names are host declarations, not credentials.
//! This does not activate Agentd, bypass inference.control, invoke tools or grant
//! model/effect authority. All heads are stateless affine reference computations;
//! pure evaluation may repeat and has no exactly-once compute or budget claim.
//! Agentd still needs authenticated cohort selection, scoped artifact loading,
//! durable request admission and its original freshness/readback boundaries.

mod models;
mod route;
mod store;

#[cfg(test)]
#[path = "route_tests.rs"]
mod route_tests;

use models::Result;
use serde::Deserialize;
use serde_json::json;
use std::io::Read;
use std::io::Write;
use store::Command;
use store::MAX_COMMAND_BYTES;
use store::Store;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    command: Command,
}

fn run() -> Result<serde_json::Value> {
    let args = std::env::args_os().skip(1).collect::<Vec<_>>();
    let module_route = args.len() == 3 && args[2] == "--module-route";
    let grouped = args.len() == 3 && args[2] == "--module-route-atomic";
    if (args.len() != 2 && !module_route && !grouped) || args[0] != "--journal" {
        return Err("expected --journal PATH".into());
    }
    let mut bytes = Vec::new();
    std::io::stdin()
        .lock()
        .take(MAX_COMMAND_BYTES as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > MAX_COMMAND_BYTES {
        return Err("command capacity".into());
    }
    if module_route || grouped {
        return route::run(std::path::Path::new(&args[1]), &bytes, grouped);
    }
    let input: Input = serde_json::from_slice(&bytes)?;
    if input.schema != "hepta.native-population.command.v1" {
        return Err("unknown command schema".into());
    }
    Store::open(std::path::Path::new(&args[1]))?.execute(input.command)
}

fn main() {
    let result = run();
    let failed = result.is_err();
    let reply = match result {
        Ok(value) => {
            json!({"ok":true, "profile":"native-q24-affine-reference.v1", "grants_authority":false, "result":value})
        }
        Err(error) => {
            json!({"ok":false, "profile":"native-q24-affine-reference.v1", "grants_authority":false, "error":error.to_string()})
        }
    };
    let mut output = std::io::stdout().lock();
    if serde_json::to_writer(&mut output, &reply).is_err()
        || output.write_all(b"\n").is_err()
        || output.flush().is_err()
    {
        std::process::exit(2);
    }
    if failed {
        std::process::exit(2);
    }
}
