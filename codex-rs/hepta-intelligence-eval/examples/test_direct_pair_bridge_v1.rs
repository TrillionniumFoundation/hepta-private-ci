//! Finite test-domain bridge exercising real Memory and direct-pair APIs.
//! Literal fixture keys and an isolated oracle are not a production service.
#[cfg(unix)]
use std::io::Read;
#[cfg(unix)]
use std::io::Write;
#[cfg(unix)]
use std::path::Path;

#[cfg(unix)]
use serde_json::json;

#[cfg(unix)]
#[path = "direct_pair_support/execution.rs"]
mod execution;
#[cfg(unix)]
#[path = "direct_pair_support/factory.rs"]
mod factory;
#[cfg(unix)]
#[path = "direct_pair_support/fixture.rs"]
mod fixture;
#[cfg(unix)]
#[path = "direct_pair_support/report.rs"]
mod report;
#[cfg(unix)]
#[path = "direct_pair_support/wire.rs"]
mod wire;

#[cfg(unix)]
use wire::Result;
#[cfg(unix)]
use wire::bytes;
#[cfg(unix)]
use wire::canonical;
#[cfg(unix)]
use wire::check;

#[cfg(unix)]
async fn run() -> Result<()> {
    let args: Vec<String> = std::env::args().collect();
    check(
        args.len() == 4,
        "explicit finite fixture operation required",
    )?;
    if args[1] == "--fixture-setup" {
        return fixture::setup(Path::new(&args[2]), Path::new(&args[3])).await;
    }
    check(
        args[1] == "--fixture-config",
        "explicit test-domain host configuration required",
    )?;
    let operation = &args[3];
    if operation == "revoke-first" {
        return fixture::Loaded::load(Path::new(&args[2]), /*selected*/ None)
            .await?
            .revoke_first()
            .await;
    }
    let mut raw = Vec::new();
    std::io::stdin()
        .take(64 * 1024 * 1024 + 1)
        .read_to_end(&mut raw)?;
    check(raw.len() <= 64 * 1024 * 1024, "bounded bridge input")?;
    if operation == "make-request" {
        let seed = wire::parse(&raw, 1024 * 1024)?;
        let selected = wire::rows(&seed["task_ids"], 255)?
            .iter()
            .map(|value| wire::text(value).map(str::to_owned))
            .collect::<Result<Vec<_>>>()?;
        let loaded = fixture::Loaded::load(Path::new(&args[2]), Some(&selected)).await?;
        std::io::stdout().write_all(&factory::make_request(&loaded, &raw)?)?;
        return Ok(());
    }
    let invocation = wire::parse(&raw, 64 * 1024 * 1024)?;
    wire::closed(
        &invocation,
        &[
            "schema",
            "operation",
            "request_b64",
            "claim_b64",
            "registration_b64",
            "original_b64",
            "execution",
        ],
    )?;
    check(
        invocation["schema"] == "hepta-direct-pair-bridge-request-v1"
            && invocation["operation"] == *operation,
        "actual operation binding",
    )?;
    let request_raw = bytes(&invocation["request_b64"], 1024 * 1024)?;
    let raw_request = wire::parse(&request_raw, 1024 * 1024)?;
    let selected = wire::rows(&raw_request["plan"]["tasks"], 255)?
        .iter()
        .map(|value| wire::text(&value["task_id"]).map(str::to_owned))
        .collect::<Result<Vec<_>>>()?;
    let loaded = fixture::Loaded::load(Path::new(&args[2]), Some(&selected)).await?;
    let request = wire::request(&request_raw, loaded.artifacts()?)?;
    report::validate_request(&loaded, &request)?;
    let admitted = loaded
        .host
        .admit(
            &request.plan,
            loaded.artifacts()?,
            &request.generator,
            &request.evaluator,
        )
        .await?;
    let bridge_command = args[..3].to_vec();
    let reply = match operation.as_str() {
        "admit" => json!({
            "plan_sha256": request.plan.digest().to_string(),
            "source_use_receipt_sha256": admitted.source_use_binding.to_string(),
            "parent_command_sha256": codex_hepta_types::Digest32::of_bytes(&canonical(&loaded.config["parent_command"])?).to_string(),
            "candidate_command_sha256": codex_hepta_types::Digest32::of_bytes(&canonical(&loaded.config["candidate_command"])?).to_string(),
            "production_reward_authorized": false,
        }),
        "inputs" => {
            // The actual owner API is called immediately before each returned input.
            for (task, source) in request.plan.request().tasks.iter().zip(&loaded.receipts) {
                let original = loaded.host.input_for_task(&task.task_id).await?;
                check(
                    original == source.memory().content.as_bytes(),
                    "same original source bytes",
                )?;
            }
            let input = execution::input_manifest(&loaded, &request)?;
            check(input.len() <= 1024 * 1024, "complete input cohort bound")?;
            json!({"inputs_b64": wire::encoded(&input),
                   "input_manifest_sha256": codex_hepta_types::Digest32::of_bytes(&input).to_string()})
        }
        "observe" => {
            let claim = bytes(&invocation["claim_b64"], 1024 * 1024)?;
            execution::observe(&loaded, &request, &claim, &raw, &invocation["execution"])?
        }
        "verify" | "current" if !invocation["original_b64"].is_null() => {
            let claim = bytes(&invocation["claim_b64"], 1024 * 1024)?;
            let registration = bytes(&invocation["registration_b64"], 1024 * 1024)?;
            let original = bytes(&invocation["original_b64"], 32 * 1024 * 1024)?;
            let readback = report::verify(
                &loaded,
                &request,
                &request_raw,
                &claim,
                &registration,
                &original,
                &bridge_command,
            )
            .await?;
            if operation == "current" {
                readback["current_sources"].clone()
            } else {
                readback
            }
        }
        "current" => report::current_wire(&admitted),
        _ => return Err("unknown finite bridge operation".into()),
    };
    let output = json!({
        "schema": "hepta-direct-pair-bridge-response-v1", "operation": operation,
        "request_sha256": codex_hepta_types::Digest32::of_bytes(&request_raw).to_string(),
        "actual_binary_sha256": report::binary_digest()?.to_string(), "reply": reply,
    });
    let output = canonical(&output)?;
    check(
        output.len() <= 1024 * 1024,
        "bounded original bridge output",
    )?;
    std::io::stdout().write_all(&output)?;
    Ok(())
}

#[cfg(unix)]
#[tokio::main]
async fn main() {
    if let Err(error) = run().await {
        eprintln!("direct-pair fixture refused: {error}");
        std::process::exit(2);
    }
}

#[cfg(not(unix))]
fn main() {
    eprintln!("the direct-pair wait4/process-group fixture is explicitly Unix-only");
    std::process::exit(2);
}
