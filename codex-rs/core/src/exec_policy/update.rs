use super::ExecPolicyManager;
use super::ExecPolicyUpdateError;
use super::default_policy_path;
use super::is_policy_match;
use codex_execpolicy::Decision;
use codex_execpolicy::Error as ExecPolicyRuleError;
use codex_execpolicy::MatchOptions;
use codex_execpolicy::NetworkRuleProtocol;
use codex_execpolicy::blocking_append_allow_prefix_rule;
use codex_execpolicy::blocking_append_network_rule;
use codex_protocol::approvals::ExecPolicyAmendment;
use std::path::Path;
use std::sync::Arc;
use tokio::task::spawn_blocking;

impl ExecPolicyManager {
    pub(crate) async fn append_amendment_and_update(
        &self,
        codex_home: &Path,
        amendment: &ExecPolicyAmendment,
    ) -> Result<(), ExecPolicyUpdateError> {
        let update_guard = Arc::clone(&self.update_lock)
            .acquire_owned()
            .await
            .map_err(|_| ExecPolicyUpdateError::AddRule {
                source: ExecPolicyRuleError::InvalidRule(
                    "exec policy update semaphore closed".to_string(),
                ),
            })?;
        let policy_path = default_policy_path(codex_home);
        let prefix = amendment.command.clone();
        let policy = Arc::clone(&self.policy);
        spawn_blocking(move || {
            // Once submitted, the worker owns serialization through publication,
            // even if its async caller stops waiting for the authorized append.
            let _update_guard = update_guard;
            blocking_append_allow_prefix_rule(&policy_path, &prefix).map_err(|source| {
                ExecPolicyUpdateError::AppendRule {
                    path: policy_path,
                    source,
                }
            })?;

            let current_policy = policy.load_full();
            let match_options = MatchOptions {
                resolve_host_executables: true,
            };
            let existing_evaluation = current_policy.check_multiple_with_options(
                [&prefix],
                &|_| Decision::Forbidden,
                &match_options,
            );
            let already_allowed = existing_evaluation.decision == Decision::Allow
                && existing_evaluation.matched_rules.iter().any(|rule_match| {
                    is_policy_match(rule_match) && rule_match.decision() == Decision::Allow
                });
            if already_allowed {
                return Ok(());
            }

            let mut updated_policy = current_policy.as_ref().clone();
            updated_policy.add_prefix_rule(&prefix, Decision::Allow)?;
            policy.store(Arc::new(updated_policy));
            Ok(())
        })
        .await
        .map_err(|source| ExecPolicyUpdateError::JoinBlockingTask { source })?
    }

    pub(crate) async fn append_network_rule_and_update(
        &self,
        codex_home: &Path,
        host: &str,
        protocol: NetworkRuleProtocol,
        decision: Decision,
        justification: Option<String>,
    ) -> Result<(), ExecPolicyUpdateError> {
        let update_guard = Arc::clone(&self.update_lock)
            .acquire_owned()
            .await
            .map_err(|_| ExecPolicyUpdateError::AddRule {
                source: ExecPolicyRuleError::InvalidRule(
                    "exec policy update semaphore closed".to_string(),
                ),
            })?;
        let policy_path = default_policy_path(codex_home);
        let host = host.to_string();
        let policy = Arc::clone(&self.policy);
        spawn_blocking(move || {
            let _update_guard = update_guard;
            blocking_append_network_rule(
                &policy_path,
                &host,
                protocol,
                decision,
                justification.as_deref(),
            )
            .map_err(|source| ExecPolicyUpdateError::AppendRule {
                path: policy_path,
                source,
            })?;

            let mut updated_policy = policy.load_full().as_ref().clone();
            updated_policy.add_network_rule(&host, protocol, decision, justification)?;
            policy.store(Arc::new(updated_policy));
            Ok(())
        })
        .await
        .map_err(|source| ExecPolicyUpdateError::JoinBlockingTask { source })?
    }
}

#[cfg(test)]
#[path = "update_tests.rs"]
mod tests;
