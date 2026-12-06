use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct ArtifactOwnerMetricsV1 {
    pub requests_received: u64,
    pub requests_authenticated: u64,
    pub authentication_failures: u64,
    pub exact_replays: u64,
    pub replay_conflicts: u64,
    pub publications_succeeded: u64,
    pub publications_failed: u64,
    pub recovery_publications_succeeded: u64,
    pub withdrawal_frontiers_installed: u64,
    pub authz_reloads: u64,
    pub backups_succeeded: u64,
    pub command_failures: u64,
}

impl ArtifactOwnerMetricsV1 {
    #[must_use]
    pub fn response_json(self) -> String {
        format!(
            concat!(
                "{{\"schema\":\"hepta.learning-artifactd.metrics.v1\",",
                "\"requestsReceived\":{},\"requestsAuthenticated\":{},",
                "\"authenticationFailures\":{},\"exactReplays\":{},",
                "\"replayConflicts\":{},\"publicationsSucceeded\":{},",
                "\"publicationsFailed\":{},\"recoveryPublicationsSucceeded\":{},",
                "\"withdrawalFrontiersInstalled\":{},\"authzReloads\":{},",
                "\"backupsSucceeded\":{},\"commandFailures\":{}}}"
            ),
            self.requests_received,
            self.requests_authenticated,
            self.authentication_failures,
            self.exact_replays,
            self.replay_conflicts,
            self.publications_succeeded,
            self.publications_failed,
            self.recovery_publications_succeeded,
            self.withdrawal_frontiers_installed,
            self.authz_reloads,
            self.backups_succeeded,
            self.command_failures,
        )
    }
}

#[derive(Debug, Default)]
pub(super) struct ArtifactOwnerMetricCountersV1 {
    pub(super) requests_received: AtomicU64,
    pub(super) requests_authenticated: AtomicU64,
    pub(super) authentication_failures: AtomicU64,
    pub(super) exact_replays: AtomicU64,
    pub(super) replay_conflicts: AtomicU64,
    pub(super) publications_succeeded: AtomicU64,
    pub(super) publications_failed: AtomicU64,
    pub(super) recovery_publications_succeeded: AtomicU64,
    pub(super) withdrawal_frontiers_installed: AtomicU64,
    pub(super) authz_reloads: AtomicU64,
    pub(super) backups_succeeded: AtomicU64,
    pub(super) command_failures: AtomicU64,
}

impl ArtifactOwnerMetricCountersV1 {
    pub(super) fn snapshot(&self) -> ArtifactOwnerMetricsV1 {
        ArtifactOwnerMetricsV1 {
            requests_received: self.requests_received.load(Ordering::Relaxed),
            requests_authenticated: self.requests_authenticated.load(Ordering::Relaxed),
            authentication_failures: self.authentication_failures.load(Ordering::Relaxed),
            exact_replays: self.exact_replays.load(Ordering::Relaxed),
            replay_conflicts: self.replay_conflicts.load(Ordering::Relaxed),
            publications_succeeded: self.publications_succeeded.load(Ordering::Relaxed),
            publications_failed: self.publications_failed.load(Ordering::Relaxed),
            recovery_publications_succeeded: self
                .recovery_publications_succeeded
                .load(Ordering::Relaxed),
            withdrawal_frontiers_installed: self
                .withdrawal_frontiers_installed
                .load(Ordering::Relaxed),
            authz_reloads: self.authz_reloads.load(Ordering::Relaxed),
            backups_succeeded: self.backups_succeeded.load(Ordering::Relaxed),
            command_failures: self.command_failures.load(Ordering::Relaxed),
        }
    }
}
