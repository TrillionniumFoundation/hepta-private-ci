use pretty_assertions::assert_eq;

use super::ActorRelation;
use super::Domain;
use super::NativeAbiError;
use super::execute_with;

#[test]
fn artifact_native_boundary_rejects_cross_domain_status_and_malformed_replies() {
    let prior = 0;
    let next = 1;
    let invalid_statuses: [(Domain, &[u64]); 3] = [
        (Domain::Lifecycle, &[3, 4, 5, 6, 7, 8, u64::MAX]),
        (Domain::Iteration, &[1, 2, 5, 6, 7, 8, u64::MAX]),
        (Domain::Registry, &[1, 2, 3, 4, 8, u64::MAX]),
    ];
    for (domain, invalid) in invalid_statuses {
        for status in invalid {
            let result = execute_with(
                domain,
                prior,
                next,
                ActorRelation::Independent,
                |source, output, workspace| {
                    assert_eq!(source.len(), 48);
                    assert_eq!(workspace.len(), 0);
                    output[..8].copy_from_slice(&1_u64.to_le_bytes());
                    output[8..].copy_from_slice(&status.to_le_bytes());
                    Ok(16)
                },
            );
            assert_eq!(result, Err(()));
        }
        for written in [0_u32, 15, 17, u32::MAX] {
            assert_eq!(
                execute_with(
                    domain,
                    prior,
                    next,
                    ActorRelation::Independent,
                    |_, output, _| {
                        output[..8].copy_from_slice(&1_u64.to_le_bytes());
                        output[8..].fill(0);
                        Ok(written)
                    }
                ),
                Err(())
            );
        }
        for version in [0_u64, 2, u64::MAX] {
            assert_eq!(
                execute_with(
                    domain,
                    prior,
                    next,
                    ActorRelation::Independent,
                    |_, output, _| {
                        output[..8].copy_from_slice(&version.to_le_bytes());
                        output[8..].fill(0);
                        Ok(16)
                    }
                ),
                Err(())
            );
        }
        assert_eq!(
            execute_with(
                domain,
                prior,
                next,
                ActorRelation::Independent,
                |_, _, _| Ok(16)
            ),
            Err(())
        );
        assert_eq!(
            execute_with(
                domain,
                prior,
                next,
                ActorRelation::Independent,
                |_, _, _| Err(NativeAbiError::InvalidRequest)
            ),
            Err(())
        );
    }
}
