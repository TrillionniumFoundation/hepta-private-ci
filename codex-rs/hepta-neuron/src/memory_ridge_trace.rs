//! Test-only, per-thread counts at actual numerical call boundaries.
//! Production builds do not compile this module or its call-site hooks.

use pretty_assertions::assert_eq;
use std::cell::RefCell;
use std::io::Write;

#[derive(Clone, Copy)]
pub(super) enum Operation {
    ArtifactDecode,
    HiddenFeatures,
    CachedReadout,
    FullPredict,
    HeadQuantize,
    RidgeSolve,
}

impl Operation {
    fn index(self) -> usize {
        match self {
            Self::ArtifactDecode => 0,
            Self::HiddenFeatures => 1,
            Self::CachedReadout => 2,
            Self::FullPredict => 3,
            Self::HeadQuantize => 4,
            Self::RidgeSolve => 5,
        }
    }
}

#[derive(Clone, Copy, Default, serde::Serialize)]
struct Counter {
    entered: u64,
    completed: u64,
    refused_or_unwound: u64,
}

struct Trace {
    control: String,
    counters: [Counter; 6],
}

thread_local! { static CURRENT: RefCell<Option<Trace>> = const { RefCell::new(None) }; }

pub(super) struct Call {
    operation: Operation,
    tracked: bool,
    completed: bool,
}

impl Call {
    pub(super) fn begin(operation: Operation) -> Self {
        let tracked = CURRENT.with_borrow_mut(|slot| {
            if let Some(trace) = slot {
                trace.counters[operation.index()].entered += 1;
                true
            } else {
                false
            }
        });
        Self {
            operation,
            tracked,
            completed: false,
        }
    }

    pub(super) fn complete(mut self) {
        self.completed = true;
    }
}

impl Drop for Call {
    fn drop(&mut self) {
        if self.tracked {
            CURRENT.with_borrow_mut(|slot| {
                if let Some(trace) = slot {
                    let count = &mut trace.counters[self.operation.index()];
                    if self.completed {
                        count.completed += 1;
                    } else {
                        count.refused_or_unwound += 1;
                    }
                }
            });
        }
    }
}

pub(super) struct Scope;

impl Scope {
    pub(super) fn begin(control: &str) -> Self {
        CURRENT.with_borrow_mut(|slot| {
            assert!(slot.is_none(), "nested numerical trace scope");
            *slot = Some(Trace {
                control: control.to_string(),
                counters: [Counter::default(); 6],
            });
        });
        Self
    }
}

fn value(trace: Trace) -> serde_json::Value {
    let names = [
        "artifact_decode",
        "hidden_features",
        "cached_readout",
        "full_predict",
        "head_quantize",
        "ridge_solve",
    ];
    let counts = names
        .into_iter()
        .zip(trace.counters)
        .map(|(name, count)| (name.to_string(), serde_json::to_value(count).unwrap()))
        .collect::<serde_json::Map<_, _>>();
    serde_json::json!({"control":trace.control,"counts":counts,
        "scope":"actual same-thread call boundaries including refused calls and fixture setup; test instrumentation cost included"})
}

pub(super) fn finish(control: &str) -> serde_json::Value {
    let trace = CURRENT
        .with_borrow_mut(Option::take)
        .expect("active numerical trace");
    assert_eq!(trace.control, control);
    value(trace)
}

impl Drop for Scope {
    fn drop(&mut self) {
        if let Some(trace) = CURRENT.with_borrow_mut(Option::take) {
            // Preserve actual partial counts even when a test assertion unwinds.
            let _ = writeln!(
                std::io::stdout().lock(),
                "HEPTA_MEMORY_RIDGE_ABORTED_V1 {}",
                value(trace)
            );
        }
    }
}

pub(super) fn snapshot_counts() -> Vec<(u64, u64, u64)> {
    CURRENT.with_borrow(|slot| {
        let trace = slot.as_ref().expect("active numerical trace");
        trace
            .counters
            .iter()
            .map(|counter| {
                (
                    counter.entered,
                    counter.completed,
                    counter.refused_or_unwound,
                )
            })
            .collect()
    })
}
