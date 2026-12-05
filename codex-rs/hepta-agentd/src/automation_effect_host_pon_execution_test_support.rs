//! Bounded test synchronization at the native provider worker handoff.
use std::sync::Condvar;
use std::sync::Mutex;
use std::time::Duration;

pub(in crate::automation_effect_host) struct ProviderEntryGate {
    state: Mutex<(bool, bool)>,
    changed: Condvar,
    wait_budget: Duration,
}

impl Default for ProviderEntryGate {
    fn default() -> Self {
        Self::with_wait_budget(Duration::from_secs(2))
    }
}

impl ProviderEntryGate {
    pub(in crate::automation_effect_host) fn with_wait_budget(wait_budget: Duration) -> Self {
        Self {
            state: Mutex::new((false, false)),
            changed: Condvar::new(),
            wait_budget,
        }
    }

    pub(in crate::automation_effect_host) fn wait_for_release(&self) -> bool {
        let Ok(mut state) = self.state.lock() else {
            return false;
        };
        state.0 = true;
        self.changed.notify_all();
        self.changed
            .wait_timeout_while(state, self.wait_budget, |state| !state.1)
            .is_ok_and(|(state, _)| state.1)
    }

    #[cfg(all(
        target_os = "linux",
        any(target_arch = "x86_64", target_arch = "aarch64")
    ))]
    pub(super) fn wait_until_entered(&self) -> anyhow::Result<()> {
        let state = self
            .state
            .lock()
            .map_err(|_| anyhow::anyhow!("provider gate poisoned"))?;
        let (state, _) = self
            .changed
            .wait_timeout_while(state, Duration::from_secs(2), |state| !state.0)
            .map_err(|_| anyhow::anyhow!("provider gate poisoned"))?;
        anyhow::ensure!(
            state.0,
            "provider worker did not reach the bounded handoff gate"
        );
        Ok(())
    }

    #[cfg(all(
        target_os = "linux",
        any(target_arch = "x86_64", target_arch = "aarch64")
    ))]
    pub(super) fn release(&self) -> anyhow::Result<()> {
        let mut state = self
            .state
            .lock()
            .map_err(|_| anyhow::anyhow!("provider gate poisoned"))?;
        state.1 = true;
        self.changed.notify_all();
        Ok(())
    }
}
