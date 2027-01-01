//! Real fixed Prompt assets are prepared before the current Objective request.
//! No current Objective, Context compilation, Memory read or worker is retained.

use std::sync::Arc;
use std::sync::atomic::Ordering;
use std::time::Instant;

use anyhow::Result;
use codex_hepta_context_compiler::ExactProviderRequestTokenizerV2;
use codex_hepta_context_compiler::GenerationTokenizerArtifactV1;
use codex_hepta_types::StableId;

use super::FullFixture;
use super::GenerationState;

impl GenerationState {
    pub(super) async fn prepare_historical_prompt(&self, test: &FullFixture) -> Result<()> {
        anyhow::ensure!(
            self.prompt_assets.get().is_none(),
            "fixed Prompt assets already prepared"
        );
        let started = Instant::now();
        let historical = self
            .training_record
            .get()
            .ok_or_else(|| anyhow::anyhow!("original historical Objective absent"))?;
        let attempt_id = StableId::new(format!("prompt-assets:{}", historical.snapshot.run_id))?;
        let resource = Arc::clone(&self.resource);
        let pipeline = test.agentd._fixture.state.prompt_pipeline_owner();
        let (prepared, mut cost) = tokio::task::spawn_blocking(move || {
            let mut cost = serde_json::json!({
                "schema": "hepta.fixed-prompt-qualification-preparation-cost.v1",
                "clock": "std::time::Instant",
                "current_objective_compiled": false,
            });
            let result = (|| {
                let cold = Instant::now();
                let tokenizer = GenerationTokenizerArtifactV1::prepare_for_attempt(
                    resource.runtime.clone(),
                    resource.selection.clone(),
                    attempt_id,
                );
                cost["cold_prepare_wall_ns"] = serde_json::json!(cold.elapsed().as_nanos());
                let tokenizer = tokenizer.map_err(|error| anyhow::anyhow!("{error:?}"))?;
                let assets_started = Instant::now();
                let prepared = (|| {
                    let identity = tokenizer
                        .identity()
                        .map_err(|error| anyhow::anyhow!("{error:?}"))?;
                    anyhow::ensure!(
                        identity == resource.identity,
                        "fixed Prompt tokenizer identity changed"
                    );
                    crate::prompt_runtime::prepare_canonical_memory_prompt_fixture(
                        &pipeline,
                        resource.profile.clone(),
                        &tokenizer,
                    )
                    .map_err(|error| anyhow::anyhow!("{error}"))
                })();
                cost["fixed_assets_wall_ns"] =
                    serde_json::json!(assets_started.elapsed().as_nanos());
                let closing = Instant::now();
                let closed = tokenizer.close();
                cost["close_wall_ns"] = serde_json::json!(closing.elapsed().as_nanos());
                cost["checked_close_ok"] = serde_json::json!(closed.is_ok());
                let prepared = prepared?;
                closed.map_err(|error| anyhow::anyhow!("{error:?}"))?;
                Ok::<_, anyhow::Error>(prepared)
            })();
            cost["preparation_returned_ok"] = serde_json::json!(result.is_ok());
            (result, cost)
        })
        .await?;
        cost["total_wall_ns_including_blocking_queue"] =
            serde_json::json!(started.elapsed().as_nanos());
        eprintln!("HEPTA_FIXED_PROMPT_PREPARATION_COST={cost}");
        let prepared = prepared?;
        anyhow::ensure!(
            self.prompt_assets.set(prepared).is_ok(),
            "one fixed Prompt preparation"
        );
        let current = StableId::new(test.agentd.request.body.run_id.clone())?;
        anyhow::ensure!(
            test.agentd.owner.get(&current)?.is_none(),
            "current Objective was not prepublished"
        );
        anyhow::ensure!(
            test.observed.build_calls.load(Ordering::SeqCst) == 0
                && test.observed.plan_calls.load(Ordering::SeqCst) == 0,
            "fixed Prompt preparation did not build or plan the current request"
        );
        Ok(())
    }
}
