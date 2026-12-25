//! Immutable external-system inventory digests and their manifest binding.

use super::ManifestContractErrorV1;
use super::UtcTimestampV1;
use super::manifest_type_id;
use super::require_digest;
use crate::CanonicalFieldV1;
use crate::CanonicalValueV1;
use crate::Digest32;
use crate::StableId;
use crate::canonical_digest_v1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum ExternalSystemClassV1 {
    DebianHost,
    DebianService,
    PosixHost,
    PosixService,
    DigitalAdapter,
}

impl ExternalSystemClassV1 {
    #[must_use]
    pub const fn id(self) -> &'static str {
        match self {
            Self::DebianHost => "debian_host",
            Self::DebianService => "debian_service",
            Self::PosixHost => "posix_host",
            Self::PosixService => "posix_service",
            Self::DigitalAdapter => "digital_adapter",
        }
    }

    pub fn from_id(value: &str) -> Result<Self, ManifestContractErrorV1> {
        match value {
            "debian_host" => Ok(Self::DebianHost),
            "debian_service" => Ok(Self::DebianService),
            "posix_host" => Ok(Self::PosixHost),
            "posix_service" => Ok(Self::PosixService),
            "digital_adapter" => Ok(Self::DigitalAdapter),
            _ => Err(ManifestContractErrorV1::InvalidEnum("system_class")),
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ExternalSystemManifestV1 {
    system_id: StableId,
    system_class: ExternalSystemClassV1,
    host_identity_digest: Digest32,
    os_release_digest: Digest32,
    package_inventory_digest: Digest32,
    service_graph_digest: Digest32,
    filesystem_scope_digest: Digest32,
    identity_map_digest: Digest32,
    network_surface_digest: Digest32,
    secret_reference_digest: Digest32,
    observed_at: UtcTimestampV1,
    authorization_witness: Digest32,
}

impl ExternalSystemManifestV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        system_id: StableId,
        system_class: ExternalSystemClassV1,
        host_identity_digest: Digest32,
        os_release_digest: Digest32,
        package_inventory_digest: Digest32,
        service_graph_digest: Digest32,
        filesystem_scope_digest: Digest32,
        identity_map_digest: Digest32,
        network_surface_digest: Digest32,
        secret_reference_digest: Digest32,
        observed_at: &str,
        authorization_witness: Digest32,
    ) -> Result<Self, ManifestContractErrorV1> {
        let value = Self {
            system_id,
            system_class,
            host_identity_digest,
            os_release_digest,
            package_inventory_digest,
            service_graph_digest,
            filesystem_scope_digest,
            identity_map_digest,
            network_surface_digest,
            secret_reference_digest,
            observed_at: UtcTimestampV1::new(observed_at)
                .map_err(|_| ManifestContractErrorV1::InvalidTimestamp("observed_at"))?,
            authorization_witness,
        };
        value.validate()?;
        Ok(value)
    }

    pub fn validate(&self) -> Result<(), ManifestContractErrorV1> {
        for (name, digest) in [
            ("host_identity_digest", self.host_identity_digest),
            ("os_release_digest", self.os_release_digest),
            ("package_inventory_digest", self.package_inventory_digest),
            ("service_graph_digest", self.service_graph_digest),
            ("filesystem_scope_digest", self.filesystem_scope_digest),
            ("identity_map_digest", self.identity_map_digest),
            ("network_surface_digest", self.network_surface_digest),
            ("secret_reference_digest", self.secret_reference_digest),
            ("authorization_witness", self.authorization_witness),
        ] {
            require_digest(digest, name)?;
        }
        Ok(())
    }

    pub fn semantic_digest(&self) -> Result<Digest32, ManifestContractErrorV1> {
        self.validate()?;
        let type_id = manifest_type_id("platform.types:external-system-manifest-v1")?;
        let fields = [
            CanonicalFieldV1 {
                name: "authorization_witness",
                value: CanonicalValueV1::Digest(self.authorization_witness),
            },
            CanonicalFieldV1 {
                name: "filesystem_scope_digest",
                value: CanonicalValueV1::Digest(self.filesystem_scope_digest),
            },
            CanonicalFieldV1 {
                name: "host_identity_digest",
                value: CanonicalValueV1::Digest(self.host_identity_digest),
            },
            CanonicalFieldV1 {
                name: "identity_map_digest",
                value: CanonicalValueV1::Digest(self.identity_map_digest),
            },
            CanonicalFieldV1 {
                name: "network_surface_digest",
                value: CanonicalValueV1::Digest(self.network_surface_digest),
            },
            CanonicalFieldV1 {
                name: "observed_at",
                value: CanonicalValueV1::Text(self.observed_at.as_str()),
            },
            CanonicalFieldV1 {
                name: "os_release_digest",
                value: CanonicalValueV1::Digest(self.os_release_digest),
            },
            CanonicalFieldV1 {
                name: "package_inventory_digest",
                value: CanonicalValueV1::Digest(self.package_inventory_digest),
            },
            CanonicalFieldV1 {
                name: "secret_reference_digest",
                value: CanonicalValueV1::Digest(self.secret_reference_digest),
            },
            CanonicalFieldV1 {
                name: "service_graph_digest",
                value: CanonicalValueV1::Digest(self.service_graph_digest),
            },
            CanonicalFieldV1 {
                name: "system_class",
                value: CanonicalValueV1::Text(self.system_class.id()),
            },
            CanonicalFieldV1 {
                name: "system_id",
                value: CanonicalValueV1::StableId(&self.system_id),
            },
        ];
        canonical_digest_v1(&type_id, /*schema_version*/ 1, &fields)
            .map_err(ManifestContractErrorV1::Canonical)
    }

    #[must_use]
    pub fn system_id(&self) -> &StableId {
        &self.system_id
    }

    #[must_use]
    pub const fn system_class(&self) -> ExternalSystemClassV1 {
        self.system_class
    }

    #[must_use]
    pub const fn host_identity_digest(&self) -> Digest32 {
        self.host_identity_digest
    }

    #[must_use]
    pub const fn os_release_digest(&self) -> Digest32 {
        self.os_release_digest
    }

    #[must_use]
    pub const fn package_inventory_digest(&self) -> Digest32 {
        self.package_inventory_digest
    }

    #[must_use]
    pub const fn service_graph_digest(&self) -> Digest32 {
        self.service_graph_digest
    }

    #[must_use]
    pub const fn filesystem_scope_digest(&self) -> Digest32 {
        self.filesystem_scope_digest
    }

    #[must_use]
    pub const fn identity_map_digest(&self) -> Digest32 {
        self.identity_map_digest
    }

    #[must_use]
    pub const fn network_surface_digest(&self) -> Digest32 {
        self.network_surface_digest
    }

    #[must_use]
    pub const fn secret_reference_digest(&self) -> Digest32 {
        self.secret_reference_digest
    }

    #[must_use]
    pub fn observed_at(&self) -> &UtcTimestampV1 {
        &self.observed_at
    }

    #[must_use]
    pub const fn authorization_witness(&self) -> Digest32 {
        self.authorization_witness
    }
}

#[cfg(test)]
#[path = "manifests_external_tests.rs"]
mod tests;
