use std::collections::BTreeMap;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;

use codex_hepta_contracts::AgentId;
use codex_hepta_evidence::EVIDENCE_DATABASE_LINEAGE;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_paths::HeptaFleetRoot;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;

use super::EvidenceHost;
use super::EvidenceRuntimeProfile;
use super::VerifiedEvidenceTrustSnapshot;
use crate::AgentdIdentity;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn identity(root: &Path) -> TestResult<AgentdIdentity> {
    let fleet_root = root.canonicalize()?.join("fleet");
    let fleet = HeptaFleetRoot::parse(fleet_root.clone())?;
    let agent_id = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c39")?;
    let layout = fleet.layout().agent(&agent_id);
    std::fs::create_dir_all(layout.home_root())?;
    std::fs::set_permissions(layout.home_root(), std::fs::Permissions::from_mode(0o700))?;
    Ok(AgentdIdentity {
        agent_id,
        spawn_generation: 1,
        fleet_root,
        workspace: root.canonicalize()?,
        resources: ResourceBudget::local_default(),
        home_root: layout.home_root().to_path_buf(),
        run_root: layout.run_root().to_path_buf(),
        control_socket: layout.agentd_control_socket().to_path_buf(),
        app_server_socket: layout.app_server_socket().to_path_buf(),
        layout,
    })
}

fn directory_bytes(home: &Path) -> TestResult<BTreeMap<String, Vec<u8>>> {
    std::fs::read_dir(home)?
        .map(|entry| {
            let entry = entry?;
            Ok((
                entry.file_name().to_string_lossy().into_owned(),
                std::fs::read(entry.path())?,
            ))
        })
        .collect()
}

fn write_registry(path: &Path, agent_id: &str, schema: u32) -> TestResult<()> {
    let key = SigningKey::from_bytes(&[7_u8; 32]).verifying_key();
    let hex = key
        .as_bytes()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect::<String>();
    let issuers = format!(
        r#"[{{"issuer_id":"issuer:test","key_epoch":1,"public_key_hex":"{hex}","revoked":false,"roles":["evaluator"]}}]"#
    );
    let bytes = match schema {
        1 => format!(r#"{{"agent_id":"{agent_id}","issuers":{issuers},"schema_version":1}}"#),
        2 => format!(
            r#"{{"agent_id":"{agent_id}","generation":1,"issuers":{issuers},"predecessor_sha256":null,"schema_version":2}}"#
        ),
        _ => return Err("fixture schema must be 1 or 2".into()),
    };
    std::fs::write(path, bytes)?;
    std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600))?;
    Ok(())
}

#[tokio::test]
async fn invalid_development_registry_never_opens_or_changes_the_database() -> TestResult<()> {
    for existing_database in [false, true] {
        let temp = tempfile::tempdir()?;
        let identity = identity(temp.path())?;
        let trust = identity.home_root.join("trust.json");
        write_registry(&trust, identity.agent_id.as_str(), /*schema*/ 1)?;
        // A malformed owner file must fail before SQLite is opened, whether
        // the database is absent or contains a previous image.
        std::fs::write(&trust, b"{malformed owner registry")?;
        if existing_database {
            std::fs::write(
                identity.home_root.join(EVIDENCE_DATABASE_LINEAGE),
                b"existing database image must remain byte-identical",
            )?;
        }
        let before = directory_bytes(&identity.home_root)?;
        let result = EvidenceHost::open(
            &identity,
            trust,
            EvidenceRuntimeProfile::Development {
                recovery_frontier: None,
            },
        )
        .await;
        let error = match result {
            Ok(host) => {
                host.store.close().await;
                panic!("invalid owner registry was admitted");
            }
            Err(error) => error,
        };
        assert!(
            error
                .to_string()
                .contains("invalid evidence owner registry")
        );
        assert_eq!(directory_bytes(&identity.home_root)?, before);
    }
    Ok(())
}

#[tokio::test]
async fn development_preflight_accepts_both_registry_schemas_without_opening_a_store()
-> TestResult<()> {
    for schema in [1, 2] {
        let temp = tempfile::tempdir()?;
        let identity = identity(temp.path())?;
        let trust = identity.home_root.join("trust.json");
        write_registry(&trust, identity.agent_id.as_str(), schema)?;
        let sqlite = codex_state::SqliteConfig::from_sqlite_home(
            codex_utils_absolute_path::AbsolutePathBuf::from_absolute_path(&identity.home_root)?,
        );
        let before = directory_bytes(&identity.home_root)?;
        VerifiedEvidenceTrustSnapshot::preflight_owner_registry(
            &sqlite,
            &trust,
            identity.agent_id.as_str(),
        )?;
        assert_eq!(directory_bytes(&identity.home_root)?, before);
        let host = EvidenceHost::open(
            &identity,
            trust,
            EvidenceRuntimeProfile::Development {
                recovery_frontier: None,
            },
        )
        .await?;
        assert!(host.store.path().is_file());
        host.store.close().await;
    }
    Ok(())
}
