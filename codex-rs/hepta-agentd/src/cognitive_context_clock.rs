//! One monotonic clock per serving host. Production always reads Instant::now;
//! only an explicitly constructed unit-test host can freeze and advance it.

#[cfg(test)]
use std::sync::Arc;
#[cfg(test)]
use std::sync::Mutex;
#[cfg(test)]
use std::time::Duration;
use std::time::Instant;

#[derive(Clone, Debug, Default)]
pub(super) struct ContextPlanClock {
    #[cfg(test)]
    manual: Option<Arc<Mutex<Instant>>>,
}

impl ContextPlanClock {
    pub(super) fn now(&self) -> Instant {
        #[cfg(test)]
        if let Some(manual) = &self.manual {
            return *manual.lock().expect("manual context clock lock");
        }
        Instant::now()
    }

    #[cfg(test)]
    pub(super) fn frozen(now: Instant) -> Self {
        Self {
            manual: Some(Arc::new(Mutex::new(now))),
        }
    }

    #[cfg(test)]
    pub(super) fn advance(&self, duration: Duration) {
        let mut now = self
            .manual
            .as_ref()
            .expect("explicit manual context clock")
            .lock()
            .expect("manual context clock lock");
        *now = now
            .checked_add(duration)
            .expect("manual context clock overflow");
    }
}
