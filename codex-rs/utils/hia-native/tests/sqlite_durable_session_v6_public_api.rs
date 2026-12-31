//! Actual opt-in V6 public API consumption. These tests create their own SQLite
//! databases with the already admitted provider; they do not replace the original
//! producer, C controls, owner qualification, or production writer.
#![cfg(feature = "sqlite-error-capture")]

use codex_utils_hia_native::sqlite_error_capture::Artifact;
use codex_utils_hia_native::sqlite_error_capture::Artifacts;
use codex_utils_hia_native::sqlite_error_capture::Bind;
use codex_utils_hia_native::sqlite_error_capture::BoundaryError;
use codex_utils_hia_native::sqlite_error_capture::Call;
use codex_utils_hia_native::sqlite_error_capture::Effect;
use codex_utils_hia_native::sqlite_error_capture::Library;
use codex_utils_hia_native::sqlite_error_capture::ResultSnapshot;
use codex_utils_hia_native::sqlite_error_capture::Statement;
use codex_utils_hia_native::sqlite_error_capture::durable::CommitDisposition;
use codex_utils_hia_native::sqlite_error_capture::durable::DurableSession;
use sha2::Digest;
use sha2::Sha256;
use std::ffi::CStr;
use std::ffi::CString;
use std::ffi::c_char;
use std::ffi::c_int;
use std::ffi::c_void;
use std::fs::File;
use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::path::Path;
use std::path::PathBuf;
use std::ptr::NonNull;

const PACKAGE_ENV: &str = "HIA_SQLITE_DURABLE_SESSION_V6_PACKAGE";
const OUTPUT_ENV: &str = "HIA_SQLITE_V6_PUBLIC_API_DIR";
const LEASE: &str = "v6-public-api-lease";
const EVENT_HASH: &str = "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc";
const SQLITE_IMPORTS: [&str; 24] = [
    "sqlite3_bind_int64",
    "sqlite3_bind_parameter_count",
    "sqlite3_bind_text64",
    "sqlite3_close",
    "sqlite3_column_count",
    "sqlite3_column_value",
    "sqlite3_errmsg",
    "sqlite3_exec",
    "sqlite3_extended_errcode",
    "sqlite3_finalize",
    "sqlite3_get_autocommit",
    "sqlite3_open_v2",
    "sqlite3_prepare_v2",
    "sqlite3_step",
    "sqlite3_value_blob",
    "sqlite3_value_bytes",
    "sqlite3_value_dup",
    "sqlite3_value_free",
    "sqlite3_value_int64",
    "sqlite3_value_type",
    "sqlite3_last_insert_rowid",
    "sqlite3_changes",
    "sqlite3_extended_result_codes",
    "sqlite3_busy_timeout",
];

fn canonical_environment(name: &str) -> PathBuf {
    let path =
        PathBuf::from(std::env::var_os(name).unwrap_or_else(|| panic!("{name} is required")));
    assert!(path.is_absolute(), "{name} must be absolute");
    assert_eq!(path.canonicalize().expect("canonical input"), path);
    path
}

fn artifact(path: PathBuf) -> Artifact {
    let bytes = std::fs::read(&path).expect("read admitted artifact");
    Artifact {
        path,
        bytes: bytes.len().try_into().expect("artifact length"),
        sha256: Sha256::digest(&bytes).into(),
    }
}

fn quote(value: &str) -> String {
    let mut result = String::from("\"");
    for ch in value.chars() {
        match ch {
            '"' => result.push_str("\\\""),
            '\\' => result.push_str("\\\\"),
            '\n' => result.push_str("\\n"),
            '\r' => result.push_str("\\r"),
            '\t' => result.push_str("\\t"),
            '\0'..='\u{1f}' => result.push_str(&format!("\\u{:04x}", u32::from(ch))),
            _ => result.push(ch),
        }
    }
    result.push('"');
    result
}

fn artifact_json(value: &Artifact) -> String {
    let hash: String = value
        .sha256
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect();
    format!(
        "{{\"path\":{},\"bytes\":{},\"sha256\":{}}}",
        quote(value.path.to_str().expect("UTF-8 artifact path")),
        value.bytes,
        quote(&hash)
    )
}

struct Evidence {
    directory: PathBuf,
    name: &'static str,
    log: File,
    artifacts: Artifacts,
    namespace_id: i64,
}

impl Evidence {
    fn record(&mut self, role: &str, value: impl std::fmt::Debug) {
        writeln!(
            self.log,
            "{{\"role\":{},\"observed\":{}}}",
            quote(role),
            quote(&format!("{value:?}"))
        )
        .expect("retain actual observation");
        self.log.flush().expect("flush actual observation");
    }

    fn effect(
        &mut self,
        role: &str,
        effect: &Effect,
        sqlite_rc: i32,
        request: u64,
        acknowledgement: u64,
    ) -> ResultSnapshot {
        self.record(role, (&effect.returned, &effect.result, &effect.errors));
        assert_eq!(effect.returned, 0, "{role}");
        assert!(
            effect.errors.is_ok(),
            "{role}: detached errors were not captured"
        );
        let result = effect.result.expect("actual result frame");
        assert_eq!(result.bridge_status, 0, "{role}");
        assert_eq!(result.semantic_code, 0, "{role}");
        assert_eq!(result.sqlite_rc, sqlite_rc, "{role}");
        assert_eq!(result.request_event, request, "{role}");
        assert_eq!(result.acknowledgement_event, acknowledgement, "{role}");
        assert_eq!(result.physical_slots_known, 1, "{role}");
        result
    }

    fn finish(self) {
        self.log.sync_all().expect("sync observations");
        let report = format!(
            "{{\"schema\":\"codex.hia.sqlite-v6-public-api.v1\",\"test\":{},\
             \"passed\":true,\"rust_public_api_executed\":true,\
             \"production_writer_migrated\":false,\"hermetic_host_runtime_claimed\":false,\
             \"namespace_id\":{},\"artifacts\":{{\"bridge\":{},\"sqlite\":{},\"policy\":{}}}}}\n",
            quote(self.name),
            self.namespace_id,
            artifact_json(&self.artifacts.bridge),
            artifact_json(&self.artifacts.sqlite),
            artifact_json(&self.artifacts.policy)
        );
        let mut file = File::options()
            .write(true)
            .create_new(true)
            .open(self.directory.join("result.json"))
            .expect("fresh completed-case report");
        file.write_all(report.as_bytes())
            .expect("write completed-case report");
        file.sync_all().expect("sync completed-case report");
        File::open(&self.directory)
            .expect("open case directory")
            .sync_all()
            .expect("sync case directory");
    }
}

// This fixture helper only creates the table. Every resource-policy operation,
// SQL10 insert, COMMIT and SQL8/SQL9 read below uses the actual public Rust API.
type Open = unsafe extern "C" fn(*const c_char, *mut *mut c_void, c_int, *const c_char) -> c_int;
type ExecCallback =
    unsafe extern "C" fn(*mut c_void, c_int, *mut *mut c_char, *mut *mut c_char) -> c_int;
type Exec = unsafe extern "C" fn(
    *mut c_void,
    *const c_char,
    Option<ExecCallback>,
    *mut c_void,
    *mut *mut c_char,
) -> c_int;
type Close = unsafe extern "C" fn(*mut c_void) -> c_int;

struct FixtureSqlite(NonNull<c_void>);

impl FixtureSqlite {
    fn load(path: &Path) -> Self {
        let filename = CString::new(path.as_os_str().as_bytes()).expect("SQLite filename");
        // Library::load has already admitted these exact bytes before this helper
        // is entered. Keep this base-namespace provider alive during the test.
        let handle = unsafe { libc::dlopen(filename.as_ptr(), libc::RTLD_NOW | libc::RTLD_LOCAL) };
        let result = Self(NonNull::new(handle).expect("open fixture SQLite provider"));
        let mut namespace: libc::Lmid_t = -1;
        let status = unsafe {
            libc::dlinfo(
                result.0.as_ptr(),
                libc::RTLD_DI_LMID,
                (&mut namespace as *mut libc::Lmid_t).cast(),
            )
        };
        assert_eq!(status, 0);
        assert_eq!(namespace, libc::LM_ID_BASE);
        result
    }

    fn symbol(&self, name: &CStr) -> *mut c_void {
        unsafe {
            libc::dlerror();
        }
        let address = unsafe { libc::dlsym(self.0.as_ptr(), name.as_ptr()) };
        let error = unsafe { libc::dlerror() };
        assert!(
            !address.is_null() && error.is_null(),
            "missing fixture symbol {name:?}"
        );
        address
    }

    fn create_database(&self, path: &Path) {
        assert!(!path.exists(), "the supplemental fixture must be new");
        let filename = CString::new(path.as_os_str().as_bytes()).expect("fixture filename");
        // Concrete signatures are the SQLite C ABI; no arbitrary typed symbol cast.
        let open =
            unsafe { std::mem::transmute::<*mut c_void, Open>(self.symbol(c"sqlite3_open_v2")) };
        let exec =
            unsafe { std::mem::transmute::<*mut c_void, Exec>(self.symbol(c"sqlite3_exec")) };
        let close =
            unsafe { std::mem::transmute::<*mut c_void, Close>(self.symbol(c"sqlite3_close")) };
        let mut database = std::ptr::null_mut();
        let opened = unsafe {
            open(
                filename.as_ptr(),
                &mut database,
                0x0000_0002 | 0x0000_0004 | 0x0001_0000,
                std::ptr::null(),
            )
        };
        if opened != 0 || database.is_null() {
            if !database.is_null() {
                unsafe {
                    close(database);
                }
            }
            panic!(
                "fixture open returned {opened}, null={}",
                database.is_null()
            );
        }
        let created = unsafe {
            exec(
                database,
                c"CREATE TABLE cognitive_local_events (
                    lease_id TEXT NOT NULL, event_sequence INTEGER NOT NULL,
                    event_id TEXT NOT NULL, occurrence_key TEXT NOT NULL,
                    owner_agent_id TEXT NOT NULL, generation INTEGER NOT NULL,
                    fencing_token TEXT NOT NULL, event_kind TEXT NOT NULL,
                    payload_json TEXT NOT NULL, payload_sha256 TEXT NOT NULL,
                    previous_sha256 TEXT NOT NULL, event_sha256 TEXT NOT NULL,
                    recorded_at_unix_seconds INTEGER NOT NULL,
                    PRIMARY KEY (lease_id, event_sequence)
                );"
                .as_ptr(),
                None,
                std::ptr::null_mut(),
                std::ptr::null_mut(),
            )
        };
        // Close even when fixture DDL fails; assertions occur after the real close.
        let closed = unsafe { close(database) };
        assert_eq!(created, 0, "real fixture DDL");
        assert_eq!(closed, 0, "real fixture close");
        assert!(std::fs::metadata(path).expect("created database").len() > 0);
    }
}

impl Drop for FixtureSqlite {
    fn drop(&mut self) {
        unsafe {
            libc::dlclose(self.0.as_ptr());
        }
    }
}

fn context(name: &'static str) -> (Evidence, FixtureSqlite, Library) {
    let package = canonical_environment(PACKAGE_ENV);
    let output = canonical_environment(OUTPUT_ENV);
    assert!(!output.starts_with(&package) && !package.starts_with(&output));
    let directory = output.join(name);
    std::fs::create_dir(&directory).expect("fresh case directory");
    let artifacts = Artifacts {
        bridge: artifact(package.join("pic/artifacts/libhepta_sqlite_durable_session.so")),
        sqlite: artifact(package.join("pic/artifacts/libsqlite3-locked-0.39.1-bridge.so")),
        policy: artifact(package.join("pic/artifacts/direct-resource-policy.so")),
    };
    // Caller-computed hashes do not authorize images: the product loader also
    // enforces its independent compile-time bridge and frozen dependency hashes.
    let initial = Library::load(&artifacts).expect("original compile-time admission");
    let fixture = FixtureSqlite::load(&artifacts.sqlite.path);
    initial
        .verify_artifacts()
        .expect("unchanged admitted fixture provider");
    drop(initial);
    let library = Library::load(&artifacts).expect("public load with base namespace occupied");
    let observation = library.observation();
    assert_ne!(observation.namespace_id, 0);
    assert_eq!(observation.import_owners.len(), 25);
    for ((symbol, owner), expected) in observation.import_owners[..24].iter().zip(SQLITE_IMPORTS) {
        assert_eq!(symbol, expected);
        assert_eq!(owner, &artifacts.sqlite.path);
    }
    assert_eq!(observation.import_owners[24].0, "sqlite_resource_state");
    assert_eq!(observation.import_owners[24].1, artifacts.policy.path);
    let log = File::options()
        .write(true)
        .create_new(true)
        .open(directory.join("observations.jsonl"))
        .expect("fresh observation log");
    let mut evidence = Evidence {
        directory,
        name,
        log,
        artifacts,
        namespace_id: observation.namespace_id,
    };
    evidence.record("link-observation", observation);
    (evidence, fixture, library)
}

#[test]
fn compiled_artifact_identity_and_namespace_are_checked() {
    let (mut evidence, _fixture, library) =
        context("compiled_artifact_identity_and_namespace_are_checked");
    for role in ["bridge", "sqlite", "policy"] {
        let mut wrong = evidence.artifacts.clone();
        match role {
            "bridge" => wrong.bridge.sha256[0] ^= 1,
            "sqlite" => wrong.sqlite.sha256[0] ^= 1,
            "policy" => wrong.policy.sha256[0] ^= 1,
            _ => unreachable!(),
        }
        match Library::load(&wrong) {
            Err(BoundaryError::Rejected(message)) => {
                assert_eq!(message, "artifact is not the image admitted at compilation");
                evidence.record("wrong-image-rejected", (role, message));
            }
            _ => panic!("wrong {role} identity was not rejected"),
        }
    }
    let mut relative = evidence.artifacts.clone();
    relative.bridge.path = PathBuf::from("libhepta_sqlite_durable_session.so");
    match Library::load(&relative) {
        Err(BoundaryError::Rejected(message)) => {
            assert_eq!(message, "artifact path must be canonical and absolute");
            evidence.record("relative-path-rejected", message);
        }
        _ => panic!("relative artifact path was not rejected"),
    }
    library
        .verify_artifacts()
        .expect("original provider unchanged");
    drop(library);
    evidence.finish();
}

#[test]
fn ordinary_public_session_opens_and_closes_its_real_resource() {
    let (mut evidence, fixture, library) =
        context("ordinary_public_session_opens_and_closes_its_real_resource");
    let database = evidence.directory.join("ordinary.sqlite");
    fixture.create_database(&database);
    let mut session = library
        .create_reconcile(41, 73, &database)
        .expect("public create");
    for (role, call, request, acknowledgement) in [
        ("ordinary-open", Call::Open, 1, 2),
        ("ordinary-begin", Call::Begin, 4, 5),
        ("ordinary-rollback", Call::Rollback, 21, 22),
        ("ordinary-close", Call::Close, 23, 24),
    ] {
        let expected = session.expected(&session.snapshot().expect("actual session snapshot"));
        let effect = session.call(call, &expected).expect("actual public call");
        let result = evidence.effect(role, &effect, 0, request, acknowledgement);
        assert!(effect.row.is_none());
        assert_eq!(result.statement_slot_live, 0);
        assert_eq!(result.connection_slot_live, i32::from(request != 23));
    }
    session.destroy().expect("destroy closed resource");
    assert!(session.snapshot().is_err());
    evidence.record("ordinary-destroyed", true);
    drop(session);
    library
        .verify_artifacts()
        .expect("ordinary provider unchanged");
    drop(library);
    evidence.finish();
}

fn durable_call(evidence: &mut Evidence, session: &mut DurableSession, role: &str, call: Call) {
    let expected = session.expected(&session.snapshot().expect("actual durable snapshot"));
    let effect = session
        .call(call, &expected)
        .expect("actual durable public call");
    let (request, acknowledgement) = match call {
        Call::Begin => (4, 5),
        Call::Finalize => (14, 15),
        Call::Rollback => (21, 22),
        Call::Close => (23, 24),
        _ => panic!("dedicated OPEN/COMMIT method required"),
    };
    evidence.effect(role, &effect, 0, request, acknowledgement);
    assert!(effect.row.is_none());
}

fn durable_open(evidence: &mut Evidence, session: &mut DurableSession, role: &str) {
    let before = session.snapshot().expect("snapshot before dedicated open");
    let expected = session.expected(&before);
    assert!(matches!(
        session.call(Call::Open, &expected),
        Err(BoundaryError::Rejected(_))
    ));
    assert_eq!(
        session
            .snapshot()
            .expect("snapshot after refused generic open"),
        before
    );
    let opened = session
        .open(&expected)
        .expect("dedicated public durable open");
    evidence.record("durable-open-profile", opened.profile);
    evidence.effect(role, &opened.effect, 0, 1, 2);
    let profile = opened.profile;
    assert_eq!((profile.version, profile.status), (1, 1));
    assert_eq!(
        profile.open_flags,
        0x0000_0002 | 0x0000_0040 | 0x0000_8000 | 0x0004_0000
    );
    assert_eq!(profile.busy_timeout_ms, 5000);
    assert_eq!(profile.open_had_handle, 1);
    assert_eq!(profile.extended_codes_called, 1);
    assert_eq!(
        (profile.busy_timeout_called, profile.busy_timeout_rc),
        (1, 0)
    );
    assert_eq!((profile.pragmas_called, profile.pragmas_rc), (1, 0));
    assert_eq!(profile.first_failure_stage, 0);
    assert_eq!(profile.configuration_calls_succeeded, 1);
}

#[test]
fn durable_public_session_commits_and_reads_an_actual_registered_event() {
    let (mut evidence, fixture, library) =
        context("durable_public_session_commits_and_reads_an_actual_registered_event");
    let database = evidence.directory.join("durable.sqlite");
    fixture.create_database(&database);
    let mut writer = library
        .create_durable_reconcile(41, 73, &database)
        .expect("public durable writer");
    durable_open(&mut evidence, &mut writer, "writer-open");
    durable_call(&mut evidence, &mut writer, "writer-begin", Call::Begin);
    assert_eq!(writer.insert_observation(), None);
    let bindings = [
        Bind::Text(LEASE),
        Bind::Integer(1),
        Bind::Text("v6-public-api-event"),
        Bind::Text("v6-public-api-occurrence"),
        Bind::Text("v6-public-api-owner"),
        Bind::Integer(7),
        Bind::Text("v6-public-api-fence"),
        Bind::Text("admitted"),
        Bind::Text(r#"{"test":"v6-public-api"}"#),
        Bind::Text("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"),
        Bind::Text("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"),
        Bind::Text(EVENT_HASH),
        Bind::Integer(1_700_000_000),
    ];
    let expected = writer.expected(&writer.snapshot().expect("before SQL10 prepare"));
    let prepared = writer
        .prepare(Statement::InsertEvent, &bindings, &expected)
        .expect("SQL10 prepare");
    let prepared_result = evidence.effect("insert-prepare", &prepared, 0, 7, 8);
    assert_eq!(prepared_result.data_status, 0);
    assert_eq!(prepared_result.bind_sqlite_rc, 0);
    assert_eq!(prepared_result.failed_bind_index, 0);
    let expected = writer.expected(&writer.snapshot().expect("before SQL10 step"));
    let inserted = writer.step(&expected).expect("SQL10 observed step");
    let inserted_result = evidence.effect("insert-step", &inserted.effect, 101, 10, 12);
    assert_eq!(inserted_result.data_status, 0);
    assert!(inserted.effect.row.is_none());
    evidence.record("insert-observation", inserted.observation);
    assert_eq!(inserted.observation.version, 1);
    assert_eq!(inserted.observation.status, 1);
    assert_eq!(inserted.observation.statement_id, 10);
    // This one new fixture inserted one row. These assertions do not add a
    // changes==1 acceptance rule to the product or reinterpret other outcomes.
    assert_eq!(inserted.observation.changes, 1);
    assert_eq!(inserted.observation.last_insert_rowid, 1);
    assert_eq!(writer.insert_observation(), Some(inserted.observation));
    durable_call(
        &mut evidence,
        &mut writer,
        "insert-finalize",
        Call::Finalize,
    );
    let before = writer.snapshot().expect("before observed commit");
    let expected = writer.expected(&before);
    assert!(matches!(
        writer.call(Call::Commit, &expected),
        Err(BoundaryError::Rejected(_))
    ));
    assert_eq!(
        writer.snapshot().expect("after refused generic commit"),
        before
    );
    let committed = writer
        .commit(&expected)
        .expect("one actual observed COMMIT");
    evidence.record("commit-disposition", committed.disposition);
    evidence.effect("commit", &committed.effect, 0, 17, 18);
    assert_eq!(committed.before_commit, before);
    assert_eq!(
        committed.last_insert_observation,
        Some(inserted.observation)
    );
    assert_eq!(committed.disposition, CommitDisposition::Committed);
    assert!(!writer.commit_unresolved());
    durable_call(&mut evidence, &mut writer, "writer-close", Call::Close);
    writer.destroy().expect("destroy committed writer");
    assert!(writer.snapshot().is_err());
    drop(writer);

    // A new actual connection reads the committed file through SQL8 and SQL9.
    // This is neither crash-recovery proof nor a production authority transfer.
    let mut reader = library
        .create_durable_reconcile(42, 74, &database)
        .expect("public durable reader");
    durable_open(&mut evidence, &mut reader, "reader-open");
    durable_call(&mut evidence, &mut reader, "reader-begin", Call::Begin);
    assert_eq!(reader.insert_observation(), None);
    let mut rows = Vec::new();
    for (statement, identity, label) in [
        (Statement::NextEventSequence, 8, "sequence"),
        (Statement::EventHead, 9, "head"),
    ] {
        let expected = reader.expected(&reader.snapshot().expect("before read prepare"));
        let prepared = reader
            .prepare(statement, &[Bind::Text(LEASE)], &expected)
            .expect("read prepare");
        evidence.effect(&format!("{label}-prepare"), &prepared, 0, 7, 8);
        let expected = reader.expected(&reader.snapshot().expect("before actual ROW"));
        let mut observed = reader.step(&expected).expect("actual read ROW");
        let row_result = evidence.effect(&format!("{label}-row"), &observed.effect, 100, 10, 11);
        assert_eq!(row_result.data_status, 0);
        assert_eq!(observed.observation.status, 0);
        let row = observed.effect.row.take().expect("detached actual row");
        assert_eq!(row.column_count(), 1);
        assert_eq!(row.statement_id(), identity);
        if identity == 8 {
            assert_eq!(row.storage_type(0).expect("integer storage"), 1);
            assert_eq!(row.integer(0).expect("actual MAX sequence"), 1);
        } else {
            assert_eq!(row.storage_type(0).expect("text storage"), 3);
            assert_eq!(
                row.text_bytes(0).expect("actual head bytes"),
                EVENT_HASH.as_bytes()
            );
        }
        rows.push(row);
        let expected = reader.expected(&reader.snapshot().expect("before actual DONE"));
        let done = reader.step(&expected).expect("actual read DONE");
        evidence.effect(&format!("{label}-done"), &done.effect, 101, 10, 12);
        assert!(done.effect.row.is_none());
        assert_eq!(done.observation.status, 0);
        durable_call(
            &mut evidence,
            &mut reader,
            &format!("{label}-finalize"),
            Call::Finalize,
        );
    }
    durable_call(
        &mut evidence,
        &mut reader,
        "reader-rollback",
        Call::Rollback,
    );
    durable_call(&mut evidence, &mut reader, "reader-close", Call::Close);
    let closed = reader.snapshot().expect("closed reader snapshot");
    assert_eq!(
        (closed.connection_slot_live, closed.statement_slot_live),
        (0, 0)
    );
    reader.destroy().expect("destroy closed reader");
    assert!(reader.snapshot().is_err());
    drop(reader);
    library
        .verify_artifacts()
        .expect("provider unchanged after actual SQL");
    drop(library);
    // Detached rows retain the exact namespace after every Session and Library
    // handle has gone; these calls still execute the original native getters.
    assert_eq!(rows[0].integer(0).expect("detached integer lifetime"), 1);
    assert_eq!(
        rows[1].text_bytes(0).expect("detached text lifetime"),
        EVENT_HASH.as_bytes()
    );
    evidence.record(
        "detached-rows-after-session-and-library-drop",
        (1, EVENT_HASH),
    );
    drop(rows);
    evidence.finish();
}
