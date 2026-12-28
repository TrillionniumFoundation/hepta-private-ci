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
#[path = "process_state_tests.rs"]
mod tests;
