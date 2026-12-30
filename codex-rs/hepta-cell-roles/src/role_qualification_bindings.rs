use super::RoleQualificationErrorV1;
use super::RoleQualificationHarnessV1;

impl RoleQualificationHarnessV1 {
    pub(super) fn validate_bindings(&self) -> Result<(), RoleQualificationErrorV1> {
        self.definition
            .validate()
            .map_err(RoleQualificationErrorV1::Definition)?;
        self.metric_profile
            .validate()
            .map_err(RoleQualificationErrorV1::Metric)?;
        if self.definition.role != self.metric_profile.role {
            return Err(RoleQualificationErrorV1::RoleMismatch {
                expected: self.definition.role,
                actual: self.metric_profile.role,
            });
        }
        if self.definition.objective_digest != self.metric_profile.objective_digest
            || self.definition.capability_profile.objective_digest
                != self.metric_profile.objective_digest
        {
            return Err(RoleQualificationErrorV1::Binding("metric objective"));
        }
        if self.definition.capability_profile.evaluation_profile_digest
            != self
                .metric_profile
                .content_digest()
                .map_err(RoleQualificationErrorV1::Metric)?
        {
            return Err(RoleQualificationErrorV1::Binding("metric profile"));
        }
        Ok(())
    }
}
