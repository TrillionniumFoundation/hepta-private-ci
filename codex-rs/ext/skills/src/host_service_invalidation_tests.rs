use super::HostSkillsLoadInput;
use super::HostSkillsService;
use crate::HostSkillsSnapshot;
use crate::loader::io_test_support::RecordingFileSystem;
use codex_config::CONFIG_TOML_FILE;
use codex_config::ConfigLayerEntry;
use codex_config::ConfigLayerSource;
use codex_config::ConfigLayerStack;
use codex_config::ConfigRequirementsToml;
use codex_exec_server::ExecutorFileSystem;
use codex_exec_server::LOCAL_FS;
use codex_protocol::protocol::SkillScope;
use codex_skills::SkillMetadata;
use codex_utils_absolute_path::test_support::PathBufExt;
use codex_utils_absolute_path::test_support::PathExt;
use codex_utils_path_uri::PathUri;
use pretty_assertions::assert_eq;
use std::fs;
use std::sync::Arc;
use std::time::Duration;

#[derive(Clone, Copy)]
enum Invalidation {
    Clear,
    ForceReload,
}

async fn exercise_invalidation(invalidation: Invalidation) {
    tokio::time::timeout(Duration::from_secs(10), async {
        let codex_home = tempfile::tempdir().expect("codex home");
        let cwd = tempfile::tempdir().expect("cwd");
        let project_root = cwd.path().join(".codex");
        let skill_dir = project_root.join("skills/cache-race");
        fs::create_dir_all(&skill_dir).expect("create skill directory");
        let skill_path = skill_dir.join("SKILL.md");
        fs::write(
            &skill_path,
            "---\nname: cache-race\ndescription: old description\n---\n\nold body\n",
        )
        .expect("write old skill");
        let canonical_skill_path = dunce::canonicalize(&skill_path)
            .expect("canonical skill path")
            .abs();
        let recorder = Arc::new(RecordingFileSystem::for_paused_first_read(
            LOCAL_FS.as_ref(),
            PathUri::from_abs_path(&canonical_skill_path),
        ));
        let file_system: Arc<dyn ExecutorFileSystem> = recorder.clone();
        let layers = ConfigLayerStack::new(
            vec![
                ConfigLayerEntry::new(
                    ConfigLayerSource::User {
                        file: codex_home.path().join(CONFIG_TOML_FILE).abs(),
                        profile: None,
                    },
                    toml::from_str("[skills.bundled]\nenabled = false\n")
                        .expect("user config"),
                ),
                ConfigLayerEntry::new(
                    ConfigLayerSource::Project {
                        dot_codex_folder: project_root.abs(),
                    },
                    toml::Value::Table(toml::map::Map::new()),
                ),
            ],
            Default::default(),
            ConfigRequirementsToml::default(),
        )
        .expect("config layers");
        let input = HostSkillsLoadInput::new(cwd.path().abs(), Vec::new(), layers);
        let service = HostSkillsService::new(
            codex_home.path().abs(),
            /*bundled_skills_enabled*/ false,
        );
        let first_request = service.for_request();
        let old_snapshot = first_request.snapshot_for_cwd(
            &input,
            /*force_reload*/ false,
            Some(Arc::clone(&file_system)),
        );
        tokio::pin!(old_snapshot);

        // The real file read has completed and owns the old bytes. Only delivery
        // to the loader is paused; the next read is not blocked by the test gate.
        tokio::select! {
            _ = recorder.paused_read_finished.notified() => {}
            _ = &mut old_snapshot => panic!("old snapshot completed before its read was released"),
        }

        fs::write(
            &skill_path,
            "---\nname: cache-race\ndescription: new description\n---\n\nnew body\n",
        )
        .expect("write new skill");
        let force_reload = match invalidation {
            Invalidation::Clear => {
                service.clear_cache();
                false
            }
            Invalidation::ForceReload => true,
        };
        let refreshed = service
            .for_request()
            .snapshot_for_cwd(&input, force_reload, Some(Arc::clone(&file_system)))
            .await;
        let expected = SkillMetadata {
            name: "cache-race".to_string(),
            description: "new description".to_string(),
            short_description: None,
            interface: None,
            dependencies: None,
            policy: None,
            path_to_skills_md: canonical_skill_path,
            scope: SkillScope::Repo,
            plugin_id: None,
            remote_plugin_id: None,
        };
        let selected_skill = |snapshot: &HostSkillsSnapshot| {
            snapshot
                .outcome()
                .skills
                .iter()
                .find(|skill| skill.name == "cache-race")
                .cloned()
                .expect("project skill")
        };
        assert_eq!(selected_skill(&refreshed), expected);

        recorder.paused_read_gate.add_permits(/*n*/ 1);
        let old_snapshot = old_snapshot.await;
        assert_eq!(
            selected_skill(&old_snapshot),
            SkillMetadata {
                description: "old description".to_string(),
                ..expected
            }
        );
        let subsequent = service
            .for_request()
            .snapshot_for_cwd(
                &input,
                /*force_reload*/ false,
                Some(Arc::clone(&file_system)),
            )
            .await;
        assert_eq!(subsequent.outcome().skills, refreshed.outcome().skills);
        assert!(std::ptr::eq(subsequent.outcome(), refreshed.outcome()));
    })
    .await
    .expect("invalidation handshake should complete");
}

#[tokio::test]
async fn clear_cache_retires_the_in_flight_cwd_snapshot() {
    exercise_invalidation(Invalidation::Clear).await;
}

#[tokio::test]
async fn force_reload_retires_the_in_flight_cwd_snapshot() {
    exercise_invalidation(Invalidation::ForceReload).await;
}
