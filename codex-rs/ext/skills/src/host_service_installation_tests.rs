use super::HostSkillsLoadInput;
use super::HostSkillsService;
use codex_config::CONFIG_TOML_FILE;
use codex_config::ConfigLayerEntry;
use codex_config::ConfigLayerSource;
use codex_config::ConfigLayerStack;
use codex_config::ConfigRequirementsToml;
use codex_exec_server::LOCAL_FS;
use codex_protocol::protocol::Product;
use codex_protocol::protocol::SkillScope;
use codex_skills::system_cache_root_dir;
use codex_utils_absolute_path::AbsolutePathBuf;
use std::fs;
use std::fs::OpenOptions;
use std::future::Future;
use std::future::poll_fn;
use std::sync::Arc;
use std::sync::mpsc;
use std::task::Poll;
use std::thread;
use std::time::Duration;

enum LoadPath {
    Config,
    Cwd,
}

fn input(codex_home: &AbsolutePathBuf, cwd: AbsolutePathBuf) -> HostSkillsLoadInput {
    let user = ConfigLayerEntry::new(
        ConfigLayerSource::User {
            file: codex_home.join(CONFIG_TOML_FILE),
            profile: None,
        },
        toml::Value::Table(Default::default()),
    );
    let stack = ConfigLayerStack::new(
        vec![user],
        Default::default(),
        ConfigRequirementsToml::default(),
    )
    .expect("config stack");
    HostSkillsLoadInput::new(cwd, Vec::new(), stack)
}

fn assert_install_wait_allows_runtime_timer(path: LoadPath) {
    let home_dir = tempfile::tempdir().expect("home");
    let cwd_dir = tempfile::tempdir().expect("cwd");
    let codex_home =
        AbsolutePathBuf::from_absolute_path(home_dir.path()).expect("absolute home");
    let cwd = AbsolutePathBuf::from_absolute_path(cwd_dir.path()).expect("absolute cwd");
    let skills_dir = codex_home.join("skills");
    fs::create_dir_all(skills_dir.as_path()).expect("skills directory");
    let held_lock = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(skills_dir.join(".codex-system-skills.lock").as_path())
        .expect("installer lock file");
    held_lock.lock().expect("hold installer lock");
    let (timer_tx, timer_rx) = mpsc::channel();
    let worker_home = codex_home.clone();
    let worker = thread::spawn(move || {
        tokio::runtime::Builder::new_current_thread()
            .enable_all()
            .build()
            .expect("single-thread runtime")
            .block_on(async move {
                let service = HostSkillsService::new_for_async_loading(
                    worker_home.clone(),
                    Some(Product::Codex),
                );
                let input = input(&worker_home, cwd);
                let request = service.for_request();
                let mut load = std::pin::pin!(async {
                    match path {
                        LoadPath::Config => {
                            service
                                .snapshot_for_config(&input, Some(Arc::clone(&LOCAL_FS)))
                                .await
                        }
                        LoadPath::Cwd => {
                            request
                                .snapshot_for_cwd(
                                    &input,
                                    /*force_reload*/ false,
                                    Some(Arc::clone(&LOCAL_FS)),
                                )
                                .await
                        }
                    }
                });
                // Poll the real loading path while another thread still owns the file lock.
                // A synchronous installer blocks this runtime before it can poll the timer.
                let first = poll_fn(|cx| Poll::Ready(load.as_mut().poll(cx))).await;
                let pending = first.is_pending();
                tokio::time::sleep(Duration::from_millis(1)).await;
                let _ = timer_tx.send(pending);
                let snapshot = match first {
                    Poll::Pending => load.await,
                    Poll::Ready(snapshot) => snapshot,
                };
                snapshot
                    .outcome()
                    .skills
                    .iter()
                    .any(|skill| skill.scope == SkillScope::System)
            })
    });

    // This timeout runs outside Tokio so the failing synchronous implementation cannot
    // strand the worker. Release the lock before joining or asserting on either outcome.
    let timer_while_locked = timer_rx.recv_timeout(Duration::from_secs(5));
    drop(held_lock);
    let discovered_system_skill = worker.join().expect("loading worker");
    assert!(
        matches!(&timer_while_locked, Ok(true)),
        "a runtime timer must progress while installation is pending: {timer_while_locked:?}"
    );
    assert!(
        discovered_system_skill,
        "the load must wait for bundled installation instead of skipping system skills"
    );
}

#[test]
fn config_snapshot_waits_for_installation_without_blocking_runtime() {
    assert_install_wait_allows_runtime_timer(LoadPath::Config);
}

#[test]
fn cwd_snapshot_waits_for_installation_without_blocking_runtime() {
    assert_install_wait_allows_runtime_timer(LoadPath::Cwd);
}

#[test]
fn synchronous_constructor_keeps_eager_installation() {
    let home = tempfile::tempdir().expect("home");
    let codex_home = AbsolutePathBuf::from_absolute_path(home.path()).expect("absolute home");
    let _service = HostSkillsService::new(codex_home.clone(), /*bundled_skills_enabled*/ true);
    assert!(
        system_cache_root_dir(&codex_home)
            .join(".codex-system-skills.marker")
            .as_path()
            .is_file()
    );
}
