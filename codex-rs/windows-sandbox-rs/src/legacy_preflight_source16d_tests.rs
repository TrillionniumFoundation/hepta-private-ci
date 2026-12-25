use crate::windows_impl::run_windows_sandbox_legacy_preflight_source16d as run_windows_sandbox_legacy_preflight;

#[cfg(test)]
mod tests {
    use crate::resolved_permissions::ResolvedWindowsSandboxPermissions;
    use codex_protocol::models::PermissionProfile;
    use codex_protocol::permissions::NetworkSandboxPolicy;
    use std::collections::HashMap;
    use std::path::Path;

    fn workspace_profile(network_policy: NetworkSandboxPolicy) -> PermissionProfile {
        PermissionProfile::workspace_write_with(
            &[],
            network_policy,
            /*exclude_tmpdir_env_var*/ false,
            /*exclude_slash_tmp*/ false,
        )
    }

    fn should_apply_network_block(permission_profile: &PermissionProfile) -> bool {
        ResolvedWindowsSandboxPermissions::try_from_permission_profile_for_workspace_roots(
            permission_profile,
            &[],
        )
        .expect("managed permissions")
        .should_apply_network_block()
    }

    #[test]
    fn applies_network_block_when_access_is_disabled() {
        assert!(should_apply_network_block(&workspace_profile(
            NetworkSandboxPolicy::Restricted
        )));
    }

    #[test]
    fn skips_network_block_when_access_is_allowed() {
        assert!(!should_apply_network_block(&workspace_profile(
            NetworkSandboxPolicy::Enabled
        )));
    }

    #[test]
    fn applies_network_block_for_read_only() {
        assert!(should_apply_network_block(&PermissionProfile::read_only()));
    }

    #[test]
    fn legacy_preflight_skips_profiles_without_managed_filesystem_permissions() {
        for permission_profile in [
            PermissionProfile::Disabled,
            PermissionProfile::External {
                network: NetworkSandboxPolicy::Restricted,
            },
        ] {
            super::run_windows_sandbox_legacy_preflight(
                &permission_profile,
                &[],
                Path::new("."),
                Path::new("."),
                &HashMap::new(),
            )
            .expect("unsupported profiles do not need ACL preflight");
        }
    }
}
