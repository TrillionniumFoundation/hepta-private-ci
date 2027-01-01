//! Memoize pure expected identities within one historical verification only.
//! Stored identities are compared on every row. No stored value, successful
//! verification, fact-set digest, or trust decision is memoized.
use std::collections::BTreeMap;

use codex_hepta_contracts::AgentId;

use crate::CognitiveScope;

const MAX_ENTRIES: usize = 1024;
const MAX_KEY_PAYLOAD_BYTES: usize = 1024;
const MAX_RETAINED_PAYLOAD_BYTES: usize = 256 * 1024;

type RelationTargets = BTreeMap<String, String>;
type RelationPredicates = BTreeMap<String, RelationTargets>;
type RelationSources = BTreeMap<String, RelationPredicates>;
type OwnerScopes = BTreeMap<String, ScopeIdentities>;

#[derive(Default)]
struct ScopeIdentities {
    entities: BTreeMap<String, String>,
    relations: RelationSources,
}

/// Nested exact string keys permit borrowed lookups without allocating an
/// owned full key on a hit. Every original pure-function argument is present:
/// owner, scope projection, and the entity key or ordered relation inputs.
///
/// The byte budget counts retained key/value payload conservatively, charging
/// shared owner/scope prefixes again for each entry. Entry count also bounds
/// map-node/allocator overhead; this is not a process or total-heap byte cap.
#[derive(Default)]
pub(super) struct ExpectedIdentities {
    owners: BTreeMap<String, OwnerScopes>,
    entries: usize,
    retained_payload_bytes: usize,
    #[cfg(test)]
    timings: Timings,
}

#[cfg(test)]
#[derive(Default)]
struct Timings {
    identity: std::time::Duration,
    pure_calculation: std::time::Duration,
    reused: usize,
    computed: usize,
    uncached: usize,
}

impl ExpectedIdentities {
    pub(super) fn entity_matches(
        &mut self,
        owner: &AgentId,
        scope: &CognitiveScope,
        key: &str,
        stored: &str,
    ) -> bool {
        #[cfg(test)]
        let started = std::time::Instant::now();
        let scope_key = scope.projection_key();
        let expected = self
            .owners
            .get(owner.as_str())
            .and_then(|scopes| scopes.get(&scope_key))
            .and_then(|identities| identities.entities.get(key));
        let matches = if let Some(expected) = expected {
            let matches = expected == stored;
            #[cfg(test)]
            {
                self.timings.reused += 1;
            }
            matches
        } else {
            let expected = self.compute(|| super::canonical_entity_id(owner, scope, key));
            let matches = expected == stored;
            if let Some(next_bytes) =
                self.retained_size(&[owner.as_str(), &scope_key, key], &expected)
            {
                self.owners
                    .entry(owner.as_str().to_string())
                    .or_default()
                    .entry(scope_key)
                    .or_default()
                    .entities
                    .insert(key.to_string(), expected);
                self.entries += 1;
                self.retained_payload_bytes = next_bytes;
            } else {
                #[cfg(test)]
                {
                    self.timings.uncached += 1;
                }
            }
            matches
        };
        #[cfg(test)]
        {
            self.timings.identity += started.elapsed();
        }
        matches
    }

    pub(super) fn relation_matches(
        &mut self,
        owner: &AgentId,
        scope: &CognitiveScope,
        inputs: (&str, &str, &str),
        stored: &str,
    ) -> bool {
        #[cfg(test)]
        let started = std::time::Instant::now();
        let (from, relation, to) = inputs;
        let scope_key = scope.projection_key();
        let expected = self
            .owners
            .get(owner.as_str())
            .and_then(|scopes| scopes.get(&scope_key))
            .and_then(|identities| identities.relations.get(from))
            .and_then(|predicates| predicates.get(relation))
            .and_then(|targets| targets.get(to));
        let matches = if let Some(expected) = expected {
            let matches = expected == stored;
            #[cfg(test)]
            {
                self.timings.reused += 1;
            }
            matches
        } else {
            let expected =
                self.compute(|| super::canonical_relation_id(owner, scope, from, relation, to));
            let matches = expected == stored;
            if let Some(next_bytes) =
                self.retained_size(&[owner.as_str(), &scope_key, from, relation, to], &expected)
            {
                self.owners
                    .entry(owner.as_str().to_string())
                    .or_default()
                    .entry(scope_key)
                    .or_default()
                    .relations
                    .entry(from.to_string())
                    .or_default()
                    .entry(relation.to_string())
                    .or_default()
                    .insert(to.to_string(), expected);
                self.entries += 1;
                self.retained_payload_bytes = next_bytes;
            } else {
                #[cfg(test)]
                {
                    self.timings.uncached += 1;
                }
            }
            matches
        };
        #[cfg(test)]
        {
            self.timings.identity += started.elapsed();
        }
        matches
    }

    // A budget miss is an optimization miss, never a new acceptance rule.
    // Check complete key lengths before cloning any additional owned key.
    fn retained_size(&self, parts: &[&str], expected: &str) -> Option<usize> {
        if self.entries >= MAX_ENTRIES {
            return None;
        }
        let key_bytes = parts
            .iter()
            .try_fold(0usize, |total, part| total.checked_add(part.len()))?;
        if key_bytes > MAX_KEY_PAYLOAD_BYTES {
            return None;
        }
        let next = self
            .retained_payload_bytes
            .checked_add(key_bytes)?
            .checked_add(expected.len())?;
        (next <= MAX_RETAINED_PAYLOAD_BYTES).then_some(next)
    }

    fn compute(&mut self, compute: impl FnOnce() -> String) -> String {
        #[cfg(test)]
        let started = std::time::Instant::now();
        let expected = compute();
        #[cfg(test)]
        {
            self.timings.pure_calculation += started.elapsed();
            self.timings.computed += 1;
        }
        expected
    }

    #[cfg(test)]
    pub(super) fn report(&self, canonical: std::time::Duration) {
        if self.timings.reused > 0 || self.timings.uncached > 0 {
            eprintln!(
                "KG_EXPECTED_ID_TIMING reused={} computed={} uncached={} entries={} retained_payload_bytes={} identity_ns={} pure_calculation_ns={} other_canonical_ns={}",
                self.timings.reused,
                self.timings.computed,
                self.timings.uncached,
                self.entries,
                self.retained_payload_bytes,
                self.timings.identity.as_nanos(),
                self.timings.pure_calculation.as_nanos(),
                canonical.saturating_sub(self.timings.identity).as_nanos(),
            );
        }
    }
}

#[cfg(test)]
#[path = "cognitive_canonical_identity_memo_tests.rs"]
mod tests;
