#[derive(Clone, Debug, Default, Eq, PartialEq)]
pub(crate) struct ProcessState {
    pub(crate) has_exited: bool,
    pub(crate) exit_code: Option<i32>,
    pub(crate) failure_message: Option<String>,
    pub(crate) sandbox_denied: bool,
}

impl ProcessState {
    pub(crate) fn exited(&self, exit_code: Option<i32>) -> Self {
        let Some(exit_code) = exit_code else {
            return self
                .failed("process exit observation was lost; exit is unconfirmed".to_string());
        };
        Self {
            has_exited: true,
            exit_code: Some(exit_code),
            failure_message: self.failure_message.clone(),
            sandbox_denied: self.sandbox_denied,
        }
    }

    pub(crate) fn failed(&self, message: String) -> Self {
        Self {
            has_exited: self.has_exited,
            exit_code: self.exit_code,
            failure_message: Some(self.failure_message.clone().unwrap_or(message)),
            sandbox_denied: self.sandbox_denied,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::ProcessState;
    use pretty_assertions::assert_eq;

    #[test]
    fn failure_and_missing_status_do_not_become_observed_exit() {
        for state in [
            ProcessState::default().failed("lost".to_string()),
            ProcessState::default().exited(/*exit_code*/ None),
        ] {
            assert!(!state.has_exited);
            assert_eq!(state.exit_code, None);
            assert!(state.failure_message.is_some());
        }
    }

    #[test]
    fn a_real_exit_survives_later_failure_and_preserves_the_first_error() {
        let failed = ProcessState::default().failed("first".to_string());
        let observed = failed.exited(Some(-1)).failed("second".to_string());
        assert!(observed.has_exited);
        assert_eq!(observed.exit_code, Some(-1));
        assert_eq!(observed.failure_message.as_deref(), Some("first"));
    }
}
