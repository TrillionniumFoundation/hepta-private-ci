mod dispatch_admission;
mod operation_receipt;
mod operation_registry;
mod semantic_observation;

use dispatch_admission::write_dispatch_boundary;
use operation_receipt::PendingScript;
use operation_receipt::TerminalReceipt;
use operation_receipt::advance_page_generation;
use operation_receipt::operation_receipt;
use operation_registry::OperationRegistry;
use semantic_observation::AdmittedObservation;
use semantic_observation::MAX_SEMANTIC_OBSERVATION_BYTES;
use semantic_observation::MIN_SEMANTIC_OBSERVATION_BYTES;
use semantic_observation::ObservationState;
use semantic_observation::semantic_snapshot_script;
use semantic_observation::validate_action_target;

use std::cell::Cell;
use std::cell::RefCell;
use std::collections::HashSet;
use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::rc::Rc;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use dpi::PhysicalSize;
use serde::Deserialize;
use serde::Serialize;
use serde_json::Map;
use serde_json::Value;
use serde_json::json;
use servo::EventLoopWaker;
use servo::JSValue;
use servo::LoadStatus;
use servo::NavigationRequest;
use servo::PermissionRequest;
use servo::RenderingContext;
use servo::Servo;
use servo::ServoBuilder;
use servo::SoftwareRenderingContext;
use servo::WebView;
use servo::WebViewBuilder;
use servo::WebViewDelegate;
use sha2::Digest;
use sha2::Sha256;
use url::Url;

const SCHEMA: &str = "hepta.browser.worker-frame.v1";
const PROTOCOL_VERSION: u32 = 1;
const OPERATION_RECEIPT_SCHEMA: &str = "hepta.browser.operation-receipt.v1";
const MAX_FRAME_BYTES: usize = 1_048_576;
const MAX_SAFE_INTEGER: u64 = 9_007_199_254_740_991;

#[derive(Debug, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct Frame {
    schema: String,
    protocol_version: u32,
    session_id: String,
    generation: u64,
    sequence: u64,
    kind: String,
    request_id: String,
    payload_digest: String,
    payload: Value,
}

#[derive(Debug)]
enum HostEvent {
    Wake,
    Command(Frame),
    Fatal(String),
    Eof,
}

#[derive(Clone)]
struct Waker(mpsc::Sender<HostEvent>);

impl EventLoopWaker for Waker {
    fn clone_box(&self) -> Box<dyn EventLoopWaker> {
        Box::new(self.clone())
    }

    fn wake(&self) {
        let _ = self.0.send(HostEvent::Wake);
    }
}

struct Delegate {
    frame_ready: Arc<AtomicBool>,
    allowed_origins: HashSet<String>,
    load_revision: Rc<Cell<u64>>,
    load_overflowed: Rc<Cell<bool>>,
}

impl WebViewDelegate for Delegate {
    fn notify_new_frame_ready(&self, _webview: WebView) {
        self.frame_ready.store(true, Ordering::Release);
    }

    fn notify_load_status_changed(&self, _webview: WebView, status: LoadStatus) {
        if status == LoadStatus::Started {
            match self.load_revision.get().checked_add(1) {
                Some(revision) if revision <= MAX_SAFE_INTEGER => self.load_revision.set(revision),
                _ => self.load_overflowed.set(true),
            }
        }
    }

    fn request_navigation(&self, _webview: WebView, request: NavigationRequest) {
        let allowed = request.url.as_str() == "about:blank"
            || origin(&request.url).is_some_and(|value| self.allowed_origins.contains(&value));
        if allowed {
            request.allow();
        } else {
            request.deny();
        }
    }

    fn request_permission(&self, _webview: WebView, request: PermissionRequest) {
        request.deny();
    }
}

#[derive(Clone)]
struct StoredOperation {
    payload_digest: String,
    terminal: Option<TerminalReceipt>,
    pending_navigation: Option<PendingNavigation>,
    pending_script: Option<PendingScript>,
}

#[derive(Clone)]
struct PendingNavigation {
    page_generation: u64,
    load_revision: u64,
    target: Url,
}

#[derive(Debug, PartialEq, Eq)]
enum NavigationObservation {
    Waiting,
    MatchingDocument,
    Superseded,
    DifferentDocument,
}

impl PendingNavigation {
    fn observe(
        &self,
        current_generation: u64,
        load_revision: u64,
        current_document: Option<&Url>,
        complete: bool,
    ) -> NavigationObservation {
        if current_generation > self.page_generation || load_revision > self.load_revision {
            NavigationObservation::Superseded
        } else if current_generation < self.page_generation
            || load_revision < self.load_revision
            || !complete
        {
            NavigationObservation::Waiting
        } else if current_document == Some(&self.target) {
            NavigationObservation::MatchingDocument
        } else {
            NavigationObservation::DifferentDocument
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct DocumentIdentity {
    url: Url,
    origin: String,
    page_generation: u64,
    digest: String,
}

impl DocumentIdentity {
    fn new(url: Url, page_generation: u64, load_revision: u64) -> Option<Self> {
        let origin = origin(&url)?;
        let digest = sha256_hex(format!("{url}\0{page_generation}\0{load_revision}").as_bytes());
        Some(Self {
            url,
            origin,
            page_generation,
            digest,
        })
    }

    fn matches(&self, payload: &Value) -> bool {
        payload.get("pageGeneration").and_then(Value::as_u64) == Some(self.page_generation)
            && payload.get("documentDigest").and_then(Value::as_str) == Some(self.digest.as_str())
    }
}

// Only the private initial state may navigate without an observed document.
fn navigation_source_matches(
    page_generation: u64,
    document: Option<&DocumentIdentity>,
    payload: &Value,
) -> bool {
    match document {
        Some(document) => document.matches(payload),
        None => {
            page_generation == 0
                && payload.get("pageGeneration").and_then(Value::as_u64) == Some(0)
                && payload.get("documentDigest").is_some_and(Value::is_null)
        }
    }
}

struct Browser {
    servo: Servo,
    context: Rc<SoftwareRenderingContext>,
    webview: WebView,
    frame_ready: Arc<AtomicBool>,
    allowed_origins: HashSet<String>,
    page_generation: u64,
    load_revision: Rc<Cell<u64>>,
    load_overflowed: Rc<Cell<bool>>,
    requested_load_revision: u64,
    seen_load_revision: u64,
    reserved_load_revision: Option<u64>,
    operations: OperationRegistry,
    observations: ObservationState,
}

impl Browser {
    fn new(allowed_origins: HashSet<String>, waker: Waker) -> Result<Self, String> {
        let context = Rc::new(
            SoftwareRenderingContext::new(PhysicalSize::new(1280, 720))
                .map_err(|error| format!("software rendering context failed: {error:?}"))?,
        );
        context
            .make_current()
            .map_err(|error| format!("make_current failed: {error:?}"))?;
        let servo = ServoBuilder::default()
            .event_loop_waker(Box::new(waker))
            .build();
        servo.setup_logging();
        let frame_ready = Arc::new(AtomicBool::new(false));
        let load_revision = Rc::new(Cell::new(0));
        let load_overflowed = Rc::new(Cell::new(false));
        let delegate = Rc::new(Delegate {
            frame_ready: frame_ready.clone(),
            allowed_origins: allowed_origins.clone(),
            load_revision: load_revision.clone(),
            load_overflowed: load_overflowed.clone(),
        });
        let webview = WebViewBuilder::new(&servo, context.clone())
            .url(Url::parse("about:blank").expect("literal about:blank is valid"))
            .delegate(delegate)
            .build();
        let mut browser = Self {
            servo,
            context,
            webview,
            frame_ready,
            allowed_origins,
            page_generation: 0,
            load_revision,
            load_overflowed,
            requested_load_revision: 0,
            seen_load_revision: 0,
            reserved_load_revision: None,
            operations: OperationRegistry::new(),
            observations: ObservationState::default(),
        };
        let deadline = Instant::now() + Duration::from_secs(5);
        while !browser.current_load_is_complete() {
            browser.pump()?;
            if Instant::now() >= deadline && !browser.current_load_is_complete() {
                return Err("initial WebView document did not finish loading".to_string());
            }
            thread::sleep(Duration::from_millis(2));
        }
        Ok(browser)
    }

    fn pump(&mut self) -> Result<(), String> {
        self.servo.spin_event_loop();
        if self.frame_ready.swap(false, Ordering::AcqRel) {
            self.webview.paint();
            self.context.present();
        }
        if self.load_overflowed.get() {
            return Err("page load revision exhausted".to_string());
        }
        let revision = self.load_revision.get();
        let (generation, reservation) = advance_page_generation(
            self.page_generation,
            self.seen_load_revision,
            revision,
            self.reserved_load_revision,
        )?;
        self.page_generation = generation;
        self.reserved_load_revision = reservation;
        self.seen_load_revision = revision;
        Ok(())
    }

    fn current_url(&self) -> Result<Url, String> {
        self.webview
            .url()
            .ok_or_else(|| "WebView has no current URL".to_string())
    }

    fn current_load_is_complete(&self) -> bool {
        self.load_revision.get() >= self.requested_load_revision
            && self.webview.load_status() == LoadStatus::Complete
    }

    fn current_document(&self) -> Result<DocumentIdentity, String> {
        if self.page_generation == 0 || !self.current_load_is_complete() {
            return Err("no authorized web document has been loaded".to_string());
        }
        DocumentIdentity::new(
            self.current_url()?,
            self.page_generation,
            self.load_revision.get(),
        )
        .ok_or_else(|| "current document has no HTTP(S) origin".to_string())
    }

    fn observe(&mut self, observation_budget: usize) -> Result<Value, String> {
        self.observations.invalidate();
        self.pump()?;
        let document = self.current_document()?;
        if !self.allowed_origins.contains(&document.origin) {
            return Err("current document origin is outside the admitted set".to_string());
        }
        if observation_budget < MIN_SEMANTIC_OBSERVATION_BYTES {
            return Err(format!(
                "observationBudget must be at least {MIN_SEMANTIC_OBSERVATION_BYTES} bytes"
            ));
        }
        let budget = observation_budget.min(MAX_SEMANTIC_OBSERVATION_BYTES);
        let observation =
            self.evaluate_json(semantic_snapshot_script(budget), Duration::from_secs(5))?;
        self.pump()?;
        if self.current_document().ok().as_ref() != Some(&document) {
            return Err("document changed during semantic observation".to_string());
        }
        self.observations.admit(document, observation, budget)
    }

    fn dispatch(
        &mut self,
        frame: &Frame,
        admitted: impl FnOnce() -> Result<(), String>,
    ) -> Result<Value, String> {
        let operation_id = string_field(&frame.payload, "operationId")?;
        if let Some(prior) = self
            .operations
            .replay(operation_id, &frame.payload_digest)?
        {
            admitted()?;
            return Ok(operation_receipt(
                operation_id,
                prior,
                self.page_generation,
                self.current_document().ok().as_ref(),
            ));
        }
        let action = frame
            .payload
            .get("typedAction")
            .and_then(Value::as_object)
            .ok_or_else(|| "typedAction must be an object".to_string())?;
        let kind = action
            .get("kind")
            .and_then(Value::as_str)
            .ok_or_else(|| "typedAction.kind must be a string".to_string())?;
        // Reserve the immutable identity before any WebView effect. A timeout
        // or evaluation error must not turn a later duplicate into redispatch.
        self.operations
            .reserve(operation_id, &frame.payload_digest)?;
        // Unsupported typed capabilities retain their existing explicit failure.
        if matches!(kind, "credential" | "upload" | "download") {
            admitted()?;
            return self.finish_operation_observation(
                operation_id,
                &failed(kind, "capability_not_connected"),
            );
        }
        let (physical_payload, snapshot) =
            self.prepare_observed_source(&frame.payload, action, kind)?;
        // The original identity is retained before acknowledging admission.
        // A failed acknowledgement cannot enter a new WebView effect.
        admitted()?;
        let guarded_script = |script: String| {
            snapshot
                .as_ref()
                .ok_or_else(|| "page-local action lacks a semantic observation".to_string())?
                .guard_script(&script)
        };
        // A fresh observation is required for each new effect. Original
        // operation replays return above and never consume another snapshot.
        self.observations.invalidate();
        let (receipt, pending_navigation) = match kind {
            "navigate" => self.navigate(operation_id, action, &physical_payload)?,
            "click" => (
                self.fixed_script(
                    operation_id,
                    guarded_script(fixed_click(action)?)?,
                    kind,
                    &physical_payload,
                )?,
                None,
            ),
            "type" => (
                self.fixed_script(
                    operation_id,
                    guarded_script(fixed_type(action)?)?,
                    kind,
                    &physical_payload,
                )?,
                None,
            ),
            "focus" => (
                self.fixed_script(
                    operation_id,
                    guarded_script(fixed_focus(action)?)?,
                    kind,
                    &physical_payload,
                )?,
                None,
            ),
            "scroll" => (
                self.fixed_script(
                    operation_id,
                    guarded_script(fixed_scroll(action)?)?,
                    kind,
                    &physical_payload,
                )?,
                None,
            ),
            "wait" => (self.wait(action, &physical_payload)?, None),
            "credential" | "upload" | "download" => {
                (failed(kind, "capability_not_connected"), None)
            }
            _ => return Err("typedAction.kind is not registered by worker".to_string()),
        };
        self.operations
            .get_mut(operation_id)
            .ok_or_else(|| "operation disappeared during dispatch".to_string())?
            .pending_navigation = pending_navigation;
        self.finish_operation_observation(operation_id, &receipt)
    }

    fn prepare_observed_source(
        &mut self,
        payload: &Value,
        action: &Map<String, Value>,
        kind: &str,
    ) -> Result<(Value, Option<AdmittedObservation>), String> {
        self.pump()?;
        if kind == "navigate"
            && self.page_generation == 0
            && navigation_source_matches(0, None, payload)
        {
            return Ok((payload.clone(), None));
        }
        let document = self.current_document()?;
        let admitted = self.observations.prepare(&document, payload)?;
        let observation = self.evaluate_json(
            semantic_snapshot_script(admitted.budget),
            Duration::from_secs(5),
        )?;
        validate_safe_json(&observation, 0)?;
        self.pump()?;
        if self.current_document().ok().as_ref() != Some(&document) {
            return Err("document changed during action-surface revalidation".to_string());
        }
        admitted.verify_surface(&observation)?;
        validate_action_target(action, &observation)?;
        Ok((admitted.physical_payload(payload)?, Some(admitted)))
    }

    fn navigate(
        &mut self,
        operation_id: &str,
        action: &Map<String, Value>,
        payload: &Value,
    ) -> Result<(Value, Option<PendingNavigation>), String> {
        let target = action
            .get("url")
            .and_then(Value::as_str)
            .ok_or_else(|| "navigate.url must be a string".to_string())?;
        let url = Url::parse(target).map_err(|error| format!("navigate URL invalid: {error}"))?;
        let target_origin =
            origin(&url).ok_or_else(|| "navigate URL must use HTTP(S)".to_string())?;
        if !self.allowed_origins.contains(&target_origin) {
            return Ok((failed("navigate", "origin_not_allowed"), None));
        }
        if payload.get("destinationOrigin").and_then(Value::as_str) != Some(target_origin.as_str())
        {
            return Ok((
                failed("navigate", "destination_origin_does_not_match_navigation"),
                None,
            ));
        }
        self.pump()?;
        if !self.current_load_is_complete() {
            return Ok((failed("navigate", "navigation_in_progress"), None));
        }
        let document = self
            .current_document()
            .ok()
            .filter(|document| self.allowed_origins.contains(&document.origin));
        if !navigation_source_matches(self.page_generation, document.as_ref(), payload) {
            return Ok((
                failed("navigate", "source_document_identity_mismatch"),
                None,
            ));
        }
        let load_revision = self
            .load_revision
            .get()
            .checked_add(1)
            .filter(|value| *value <= MAX_SAFE_INTEGER)
            .ok_or_else(|| "load revision exhausted".to_string())?;
        self.page_generation = self
            .page_generation
            .checked_add(1)
            .filter(|value| *value <= MAX_SAFE_INTEGER)
            .ok_or_else(|| "page generation exhausted".to_string())?;
        let navigation = PendingNavigation {
            page_generation: self.page_generation,
            load_revision,
            target: url.clone(),
        };
        self.requested_load_revision = load_revision;
        self.reserved_load_revision = Some(load_revision);
        self.operations
            .get_mut(operation_id)
            .ok_or_else(|| "navigation owner disappeared before load".to_string())?
            .pending_navigation = Some(navigation.clone());
        self.webview.load(url);
        self.pump()?;
        let receipt = self.observe_navigation(&navigation);
        let pending = terminal_outcome(&receipt).is_none().then_some(navigation);
        Ok((receipt, pending))
    }

    fn observe_navigation(&self, navigation: &PendingNavigation) -> Value {
        let observed = self.current_url().ok();
        match navigation.observe(
            self.page_generation,
            self.load_revision.get(),
            observed.as_ref(),
            self.webview.load_status() == LoadStatus::Complete,
        ) {
            NavigationObservation::Waiting => json!({"terminalObserved": false}),
            NavigationObservation::MatchingDocument => {
                succeeded("navigate", &self.outcome_digest("navigate"))
            }
            NavigationObservation::Superseded => failed("navigate", "navigation_superseded"),
            NavigationObservation::DifferentDocument => failed("navigate", "target_not_observed"),
        }
    }

    fn fixed_script(
        &mut self,
        operation_id: &str,
        script: String,
        action: &str,
        payload: &Value,
    ) -> Result<Value, String> {
        self.pump()?;
        let Ok(document) = self.current_document() else {
            return Ok(failed(action, "no_loaded_document"));
        };
        if !document.matches(payload) {
            return Ok(failed(action, "source_document_identity_mismatch"));
        }
        if payload.get("destinationOrigin").and_then(Value::as_str)
            != Some(document.origin.as_str())
            || !self.allowed_origins.contains(&document.origin)
        {
            return Ok(failed(
                action,
                "destination_origin_does_not_match_current_document",
            ));
        }
        let script = bind_fixed_script(&script, &document.url)?;
        let matched = self.evaluate_bool(
            script,
            Duration::from_secs(5),
            operation_id,
            document.clone(),
            action,
        )?;
        self.pump()?;
        if self.current_document().ok().as_ref() != Some(&document) {
            return Ok(json!({"terminalObserved": false}));
        }
        if matched {
            Ok(succeeded(action, &self.outcome_digest(action)))
        } else {
            Ok(failed(action, "target_not_found_or_not_actionable"))
        }
    }

    fn wait(&mut self, action: &Map<String, Value>, payload: &Value) -> Result<Value, String> {
        self.pump()?;
        let Ok(document) = self.current_document() else {
            return Ok(failed("wait", "no_loaded_document"));
        };
        if !document.matches(payload)
            || payload.get("destinationOrigin").and_then(Value::as_str)
                != Some(document.origin.as_str())
            || !self.allowed_origins.contains(&document.origin)
        {
            return Ok(failed("wait", "source_document_identity_mismatch"));
        }
        if action.get("condition").and_then(Value::as_str) != Some("load-complete") {
            return Ok(failed("wait", "condition_not_registered"));
        }
        let timeout_ms = action
            .get("timeoutMs")
            .and_then(Value::as_u64)
            .ok_or_else(|| "wait.timeoutMs must be a positive integer".to_string())?
            .min(120_000);
        let deadline = Instant::now() + Duration::from_millis(timeout_ms);
        loop {
            self.pump()?;
            if self.current_document().ok().as_ref() != Some(&document) {
                return Ok(failed("wait", "source_document_changed_during_wait"));
            }
            if self.current_load_is_complete() {
                return Ok(succeeded("wait", &self.outcome_digest("wait")));
            }
            if Instant::now() >= deadline {
                return Ok(failed("wait", "load_not_complete_before_timeout"));
            }
            thread::sleep(Duration::from_millis(2));
        }
    }

    fn evaluate_bool(
        &mut self,
        script: String,
        timeout: Duration,
        operation_id: &str,
        source: DocumentIdentity,
        action: &str,
    ) -> Result<bool, String> {
        let result = Rc::new(RefCell::new(None));
        let callback_result = result.clone();
        self.operations
            .get_mut(operation_id)
            .ok_or_else(|| "script owner disappeared before evaluation".to_string())?
            .pending_script = Some(PendingScript {
            source,
            action: action.to_string(),
            result: result.clone(),
        });
        self.webview.evaluate_javascript(script, move |value| {
            *callback_result.borrow_mut() = Some(match value {
                Ok(JSValue::Boolean(value)) => Ok(value),
                Ok(_) => Err("fixed worker script returned an unexpected value".to_string()),
                Err(error) => Err(format!("fixed worker script evaluation failed: {error:?}")),
            });
        });
        let deadline = Instant::now() + timeout;
        loop {
            self.pump()?;
            if let Some(value) = result.borrow().as_ref() {
                return value.clone();
            }
            if Instant::now() >= deadline {
                return Err("fixed worker script evaluation timed out".to_string());
            }
            thread::sleep(Duration::from_millis(2));
        }
    }

    fn evaluate_json(&mut self, script: String, timeout: Duration) -> Result<Value, String> {
        let result = Rc::new(RefCell::new(None));
        let callback_result = result.clone();
        self.webview.evaluate_javascript(script, move |value| {
            *callback_result.borrow_mut() = Some(value);
        });
        let deadline = Instant::now() + timeout;
        loop {
            self.pump()?;
            if let Some(value) = result.borrow_mut().take() {
                return match value {
                    Ok(JSValue::String(value)) => serde_json::from_str(&value)
                        .map_err(|error| format!("semantic observation JSON invalid: {error}")),
                    Ok(_) => {
                        Err("semantic observation script returned an unexpected value".to_string())
                    }
                    Err(error) => Err(format!("semantic observation evaluation failed: {error:?}")),
                };
            }
            if Instant::now() >= deadline {
                return Err("semantic observation evaluation timed out".to_string());
            }
            thread::sleep(Duration::from_millis(2));
        }
    }

    fn reconcile(&mut self, frame: &Frame) -> Result<Value, String> {
        let operation_id = string_field(&frame.payload, "operationId")?;
        let prior = self
            .operations
            .get(operation_id)
            .cloned()
            .ok_or_else(|| "operation is unknown to worker".to_string())?;
        if prior.payload_digest != frame.payload_digest {
            return Err("reconciliation payload drifted from dispatch".to_string());
        }
        if prior.terminal.is_some() {
            return Ok(operation_receipt(operation_id, &prior, 0, None));
        }
        self.pump()?;
        let observation = if let Some(navigation) = prior.pending_navigation.as_ref() {
            self.observe_navigation(navigation)
        } else if let Some(script) = prior.pending_script.as_ref() {
            // A changed document or an unsuccessful evaluation observation
            // cannot establish that a possibly executed action failed. Keep
            // the original identity and callback alive for observation.
            script.observe(
                self.current_document().ok().as_ref(),
                &self.outcome_digest(&script.action),
            )
        } else {
            json!({"terminalObserved": false})
        };
        self.finish_operation_observation(operation_id, &observation)
    }

    fn finish_operation_observation(
        &mut self,
        operation_id: &str,
        observation: &Value,
    ) -> Result<Value, String> {
        let document = self.current_document().ok();
        let stored = self
            .operations
            .get_mut(operation_id)
            .ok_or_else(|| "operation disappeared before observation".to_string())?;
        stored.observe_terminal(
            operation_id,
            observation,
            self.page_generation,
            document.as_ref(),
        )?;
        Ok(operation_receipt(
            operation_id,
            stored,
            self.page_generation,
            document.as_ref(),
        ))
    }

    fn outcome_digest(&self, action: &str) -> String {
        let url = self
            .webview
            .url()
            .map(|value| value.to_string())
            .unwrap_or_else(|| "<none>".to_string());
        sha256_hex(
            format!(
                "{}\0{}\0{:?}\0{}",
                action,
                url,
                self.webview.load_status(),
                self.page_generation
            )
            .as_bytes(),
        )
    }
}

fn main() {
    if let Err(error) = run() {
        eprintln!("hepta-servo-worker fatal: {error}");
        std::process::exit(64);
    }
}

fn run() -> Result<(), String> {
    rustls::crypto::aws_lc_rs::default_provider()
        .install_default()
        .map_err(|_| "failed to install rustls crypto provider".to_string())?;
    let (sender, receiver) = mpsc::channel();
    let reader = sender.clone();
    thread::Builder::new()
        .name("hepta-browser-private-channel".to_string())
        .spawn(move || read_frames(reader))
        .map_err(|error| format!("private channel thread failed: {error}"))?;
    let waker = Waker(sender);
    let mut output = io::stdout().lock();
    let mut browser: Option<Browser> = None;
    let mut session: Option<String> = None;
    let mut generation: Option<u64> = None;
    let mut response_sequence = 1_u64;

    loop {
        match receiver.recv_timeout(Duration::from_millis(5)) {
            Ok(HostEvent::Wake) | Err(mpsc::RecvTimeoutError::Timeout) => {
                if let Some(browser) = browser.as_mut() {
                    browser.pump()?;
                }
            }
            Err(mpsc::RecvTimeoutError::Disconnected) | Ok(HostEvent::Eof) => return Ok(()),
            Ok(HostEvent::Fatal(error)) => return Err(error),
            Ok(HostEvent::Command(frame)) => {
                if session
                    .as_deref()
                    .is_some_and(|value| value != frame.session_id)
                {
                    return Err("frame crossed worker session".to_string());
                }
                if generation.is_some_and(|value| value != frame.generation) {
                    return Err("frame crossed worker generation".to_string());
                }
                let stop = frame.kind == "stop";
                let result = match frame.kind.as_str() {
                    "start" => {
                        if frame
                            .payload
                            .get("operationReceiptSchema")
                            .and_then(Value::as_str)
                            != Some(OPERATION_RECEIPT_SCHEMA)
                        {
                            Err("host did not declare the bound operation receipt contract"
                                .to_string())
                        } else if browser.is_some() {
                            Err("worker is already started".to_string())
                        } else {
                            let allowed = parse_allowed_origins(&frame.payload)?;
                            browser = Some(Browser::new(allowed, waker.clone())?);
                            session = Some(frame.session_id.clone());
                            generation = Some(frame.generation);
                            Ok(
                                json!({"started": true, "operationReceiptSchema": OPERATION_RECEIPT_SCHEMA}),
                            )
                        }
                    }
                    "observe" => browser
                        .as_mut()
                        .ok_or_else(|| "worker is not started".to_string())?
                        .observe(
                            frame
                                .payload
                                .get("observationBudget")
                                .and_then(Value::as_u64)
                                .filter(|value| *value <= MAX_SAFE_INTEGER)
                                .ok_or_else(|| {
                                    "observe.observationBudget must be a safe integer".to_string()
                                })?
                                .min(MAX_SEMANTIC_OBSERVATION_BYTES as u64)
                                as usize,
                        ),
                    "dispatch" => browser
                        .as_mut()
                        .ok_or_else(|| "worker is not started".to_string())?
                        .dispatch(&frame, || {
                            write_dispatch_boundary(&mut output, &frame, &mut response_sequence)
                        }),
                    "reconcile" => browser
                        .as_mut()
                        .ok_or_else(|| "worker is not started".to_string())?
                        .reconcile(&frame),
                    "stop" => Ok(json!({"stopped": true})),
                    _ => Err("host sent a non-command frame".to_string()),
                };
                let payload = match result {
                    Ok(observation) => json!({"ok": true, "observation": observation}),
                    Err(error) => json!({"ok": false, "error": error}),
                };
                write_response(&mut output, &frame, response_sequence, payload)?;
                response_sequence = response_sequence
                    .checked_add(1)
                    .ok_or_else(|| "response sequence exhausted".to_string())?;
                if stop {
                    return Ok(());
                }
            }
        }
    }
}

fn read_frames(sender: mpsc::Sender<HostEvent>) {
    let mut input = io::stdin().lock();
    let mut expected_sequence = 1_u64;
    loop {
        let mut prefix = [0_u8; 4];
        match input.read_exact(&mut prefix) {
            Ok(()) => {}
            Err(error) if error.kind() == io::ErrorKind::UnexpectedEof => {
                let _ = sender.send(HostEvent::Eof);
                return;
            }
            Err(error) => {
                let _ = sender.send(HostEvent::Fatal(format!(
                    "private channel read failed: {error}"
                )));
                return;
            }
        }
        let length = u32::from_be_bytes(prefix) as usize;
        if length == 0 || length > MAX_FRAME_BYTES {
            let _ = sender.send(HostEvent::Fatal(
                "private channel frame length invalid".to_string(),
            ));
            return;
        }
        let mut bytes = vec![0_u8; length];
        if let Err(error) = input.read_exact(&mut bytes) {
            let _ = sender.send(HostEvent::Fatal(format!(
                "private channel frame truncated: {error}"
            )));
            return;
        }
        let raw = match String::from_utf8(bytes) {
            Ok(value) => value,
            Err(_) => {
                let _ = sender.send(HostEvent::Fatal(
                    "private channel frame is not UTF-8".to_string(),
                ));
                return;
            }
        };
        let value: Value = match serde_json::from_str(&raw) {
            Ok(value) => value,
            Err(error) => {
                let _ = sender.send(HostEvent::Fatal(format!(
                    "private channel JSON invalid: {error}"
                )));
                return;
            }
        };
        if let Err(error) = validate_safe_json(&value, 0) {
            let _ = sender.send(HostEvent::Fatal(error));
            return;
        }
        if canonical_json(&value) != raw {
            let _ = sender.send(HostEvent::Fatal(
                "private channel JSON is not canonical".to_string(),
            ));
            return;
        }
        let frame: Frame = match serde_json::from_value(value) {
            Ok(frame) => frame,
            Err(error) => {
                let _ = sender.send(HostEvent::Fatal(format!(
                    "private channel frame schema invalid: {error}"
                )));
                return;
            }
        };
        if let Err(error) = validate_frame(&frame, expected_sequence) {
            let _ = sender.send(HostEvent::Fatal(error));
            return;
        }
        expected_sequence += 1;
        if sender.send(HostEvent::Command(frame)).is_err() {
            return;
        }
    }
}

fn validate_frame(frame: &Frame, sequence: u64) -> Result<(), String> {
    if frame.schema != SCHEMA || frame.protocol_version != PROTOCOL_VERSION {
        return Err("private channel protocol is unsupported".to_string());
    }
    if frame.sequence != sequence || frame.sequence == 0 {
        return Err("private channel sequence is not monotonic".to_string());
    }
    if frame.generation == 0 || frame.generation > MAX_SAFE_INTEGER {
        return Err("private channel generation is invalid".to_string());
    }
    if !stable_id(&frame.session_id) || !stable_id(&frame.request_id) {
        return Err("private channel identity is invalid".to_string());
    }
    if !matches!(
        frame.kind.as_str(),
        "start" | "observe" | "dispatch" | "reconcile" | "stop"
    ) {
        return Err("private channel command kind is not registered".to_string());
    }
    if !is_digest(&frame.payload_digest)
        || sha256_hex(canonical_json(&frame.payload).as_bytes()) != frame.payload_digest
    {
        return Err("private channel payload digest mismatch".to_string());
    }
    Ok(())
}

fn write_response(
    output: &mut impl Write,
    request: &Frame,
    sequence: u64,
    payload: Value,
) -> Result<(), String> {
    write_worker_frame(output, request, sequence, "response", payload)
}

fn write_worker_frame(
    output: &mut impl Write,
    request: &Frame,
    sequence: u64,
    kind: &str,
    payload: Value,
) -> Result<(), String> {
    let frame = json!({
        "schema": SCHEMA,
        "protocolVersion": PROTOCOL_VERSION,
        "sessionId": request.session_id,
        "generation": request.generation,
        "sequence": sequence,
        "kind": kind,
        "requestId": request.request_id,
        "payloadDigest": sha256_hex(canonical_json(&payload).as_bytes()),
        "payload": payload,
    });
    let body = canonical_json(&frame);
    if body.len() > MAX_FRAME_BYTES {
        return Err("response frame exceeds byte limit".to_string());
    }
    output
        .write_all(&(body.len() as u32).to_be_bytes())
        .and_then(|_| output.write_all(body.as_bytes()))
        .and_then(|_| output.flush())
        .map_err(|error| format!("private channel response failed: {error}"))
}

fn parse_allowed_origins(payload: &Value) -> Result<HashSet<String>, String> {
    let values = payload
        .get("allowedOrigins")
        .and_then(Value::as_array)
        .ok_or_else(|| "start.allowedOrigins must be an array".to_string())?;
    if values.len() > 128 {
        return Err("start.allowedOrigins exceeds bound".to_string());
    }
    let mut allowed = HashSet::new();
    for value in values {
        let raw = value
            .as_str()
            .ok_or_else(|| "allowed origin must be a string".to_string())?;
        let url = Url::parse(raw).map_err(|error| format!("allowed origin invalid: {error}"))?;
        let normalized =
            origin(&url).ok_or_else(|| "allowed origin must use HTTP(S)".to_string())?;
        if raw.trim_end_matches('/') != normalized || !allowed.insert(normalized) {
            return Err("allowed origin is non-canonical or duplicated".to_string());
        }
    }
    Ok(allowed)
}

fn origin(url: &Url) -> Option<String> {
    matches!(url.scheme(), "http" | "https").then(|| url.origin().ascii_serialization())
}

fn terminal_outcome(receipt: &Value) -> Option<(String, String)> {
    if receipt.get("terminalObserved").and_then(Value::as_bool) != Some(true) {
        return None;
    }
    let status = receipt.get("status")?.as_str()?;
    let digest = receipt.get("outcomeDigest")?.as_str()?;
    Some((status.to_owned(), digest.to_owned()))
}

fn succeeded(action: &str, digest: &str) -> Value {
    json!({
        "terminalObserved": true,
        "status": "succeeded",
        "outcomeDigest": digest,
        "action": action,
        "terminalReason": action,
    })
}

fn failed(action: &str, reason: &str) -> Value {
    json!({
        "terminalObserved": true,
        "status": "failed",
        "outcomeDigest": sha256_hex(format!("failed\0{action}\0{reason}").as_bytes()),
        "action": action,
        "terminalReason": reason,
    })
}

fn bind_fixed_script(script: &str, expected_url: &Url) -> Result<String, String> {
    let expected_url =
        serde_json::to_string(expected_url.as_str()).map_err(|error| error.to_string())?;
    Ok(format!(
        "(()=>{{if(location.href!=={expected_url})return false;return {script};}})()"
    ))
}

fn fixed_click(action: &Map<String, Value>) -> Result<String, String> {
    let selector = json_string(action, "selector")?;
    Ok(format!(
        "(()=>{{const e=document.querySelector({selector});if(!e)return false;e.click();return true;}})()"
    ))
}

fn fixed_focus(action: &Map<String, Value>) -> Result<String, String> {
    let selector = json_string(action, "selector")?;
    Ok(format!(
        "(()=>{{const e=document.querySelector({selector});if(!e)return false;e.focus();return true;}})()"
    ))
}

fn fixed_type(action: &Map<String, Value>) -> Result<String, String> {
    let selector = json_string(action, "selector")?;
    let text = json_string(action, "text")?;
    Ok(format!(
        "(()=>{{const e=document.querySelector({selector});if(!e||!(\"value\" in e))return false;e.focus();e.value={text};e.dispatchEvent(new Event(\"input\",{{bubbles:true}}));e.dispatchEvent(new Event(\"change\",{{bubbles:true}}));return true;}})()"
    ))
}

fn fixed_scroll(action: &Map<String, Value>) -> Result<String, String> {
    let x = action
        .get("deltaX")
        .and_then(Value::as_i64)
        .ok_or_else(|| "scroll.deltaX must be an integer".to_string())?;
    let y = action
        .get("deltaY")
        .and_then(Value::as_i64)
        .ok_or_else(|| "scroll.deltaY must be an integer".to_string())?;
    Ok(format!("(()=>{{window.scrollBy({x},{y});return true;}})()"))
}

fn json_string(action: &Map<String, Value>, name: &str) -> Result<String, String> {
    let value = action
        .get(name)
        .and_then(Value::as_str)
        .ok_or_else(|| format!("typedAction.{name} must be a string"))?;
    serde_json::to_string(value).map_err(|error| error.to_string())
}

fn string_field<'a>(value: &'a Value, name: &str) -> Result<&'a str, String> {
    value
        .get(name)
        .and_then(Value::as_str)
        .ok_or_else(|| format!("{name} must be a string"))
}

fn validate_safe_json(value: &Value, depth: usize) -> Result<(), String> {
    if depth > 32 {
        return Err("private channel JSON nesting exceeds limit".to_string());
    }
    match value {
        Value::Null | Value::Bool(_) | Value::String(_) => Ok(()),
        Value::Number(number) => {
            if number
                .as_i64()
                .is_some_and(|value| value.unsigned_abs() <= MAX_SAFE_INTEGER)
                || number
                    .as_u64()
                    .is_some_and(|value| value <= MAX_SAFE_INTEGER)
            {
                Ok(())
            } else {
                Err("private channel numbers must be safe integers".to_string())
            }
        }
        Value::Array(values) => values
            .iter()
            .try_for_each(|value| validate_safe_json(value, depth + 1)),
        Value::Object(object) => object
            .values()
            .try_for_each(|value| validate_safe_json(value, depth + 1)),
    }
}

fn canonical_json(value: &Value) -> String {
    match value {
        Value::Null => "null".to_string(),
        Value::Bool(value) => value.to_string(),
        Value::Number(value) => value.to_string(),
        Value::String(value) => {
            serde_json::to_string(value).expect("string serialization cannot fail")
        }
        Value::Array(values) => format!(
            "[{}]",
            values
                .iter()
                .map(canonical_json)
                .collect::<Vec<_>>()
                .join(",")
        ),
        Value::Object(object) => {
            let mut keys: Vec<_> = object.keys().collect();
            keys.sort();
            let fields = keys
                .into_iter()
                .map(|key| {
                    format!(
                        "{}:{}",
                        serde_json::to_string(key).unwrap(),
                        canonical_json(&object[key])
                    )
                })
                .collect::<Vec<_>>()
                .join(",");
            format!("{{{fields}}}")
        }
    }
}

fn sha256_hex(bytes: &[u8]) -> String {
    let digest = Sha256::digest(bytes);
    let mut output = String::with_capacity(64);
    for byte in digest {
        use std::fmt::Write as _;
        let _ = write!(&mut output, "{byte:02x}");
    }
    output
}

fn stable_id(value: &str) -> bool {
    !value.is_empty()
        && value.len() <= 128
        && value
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'.' | b'_' | b':' | b'-'))
}

fn is_digest(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_hexdigit() && !byte.is_ascii_uppercase())
}

#[cfg(test)]
mod navigation_tests {
    use super::DocumentIdentity;
    use super::NavigationObservation;
    use super::PendingNavigation;
    use super::bind_fixed_script;
    use super::fixed_click;
    use super::fixed_focus;
    use super::fixed_scroll;
    use super::fixed_type;
    use super::navigation_source_matches;
    use serde_json::json;
    use url::Url;

    #[test]
    fn fixed_actions_bind_the_observed_document_and_load_revision() {
        let url = Url::parse("https://example.test/form").expect("test URL");
        let document = DocumentIdentity::new(url.clone(), 3, 8).expect("HTTP document");
        let binding = json!({"pageGeneration": 3, "documentDigest": document.digest});
        assert!(document.matches(&binding));
        assert!(
            !document.matches(&json!({"pageGeneration": 2, "documentDigest": document.digest}))
        );
        assert!(!document.matches(&json!({"pageGeneration": 3, "documentDigest": null})));
        let reloaded = DocumentIdentity::new(url, 3, 9).expect("reloaded document");
        assert!(!reloaded.matches(&binding));
    }

    #[test]
    fn all_fixed_templates_check_the_observed_url_before_the_action() {
        let url = Url::parse("https://example.test/form?name=%22quote%22").expect("test URL");
        let action = json!({"selector": "#submit", "text": "value", "deltaX": 0, "deltaY": 10});
        let action = action.as_object().expect("test action");
        for template in [fixed_click, fixed_focus, fixed_type, fixed_scroll] {
            let script = template(action).expect("valid fixed action");
            let bound = bind_fixed_script(&script, &url).expect("bound script");
            assert_eq!(
                bound,
                format!(
                    "(()=>{{if(location.href!==\"https://example.test/form?name=%22quote%22\")return false;return {script};}})()"
                ),
            );
        }
    }

    #[test]
    fn navigation_requires_the_observed_source_except_at_bootstrap() {
        let url = Url::parse("https://example.test/form").expect("test URL");
        let old = DocumentIdentity::new(url.clone(), 3, 8).expect("HTTP document");
        let current = DocumentIdentity::new(url, 3, 9).expect("reloaded document");
        let bootstrap = json!({"pageGeneration":0,"documentDigest":null});
        assert!(navigation_source_matches(0, None, &bootstrap));
        assert!(!navigation_source_matches(
            0,
            None,
            &json!({"pageGeneration":0})
        ));
        assert!(!navigation_source_matches(3, Some(&current), &bootstrap));
        assert!(!navigation_source_matches(3, None, &bootstrap));
        assert!(!navigation_source_matches(
            3,
            Some(&current),
            &json!({"pageGeneration":3,"documentDigest":old.digest}),
        ));
        assert!(navigation_source_matches(
            3,
            Some(&current),
            &json!({"pageGeneration":3,"documentDigest":current.digest}),
        ));
    }

    #[test]
    fn completion_requires_the_exact_generation_and_document() {
        let target = Url::parse("https://example.test/requested").expect("test target URL");
        let other = Url::parse("https://example.test/other").expect("other test URL");
        let navigation = PendingNavigation {
            page_generation: 3,
            load_revision: 8,
            target: target.clone(),
        };
        assert_eq!(
            navigation.observe(3, 8, Some(&target), false),
            NavigationObservation::Waiting
        );
        assert_eq!(
            navigation.observe(2, 8, Some(&target), true),
            NavigationObservation::Waiting
        );
        assert_eq!(
            navigation.observe(3, 7, Some(&target), true),
            NavigationObservation::Waiting
        );
        assert_eq!(
            navigation.observe(3, 8, Some(&target), true),
            NavigationObservation::MatchingDocument
        );
        assert_eq!(
            navigation.observe(3, 8, Some(&other), true),
            NavigationObservation::DifferentDocument
        );
        assert_eq!(
            navigation.observe(4, 8, Some(&target), true),
            NavigationObservation::Superseded
        );
        assert_eq!(
            navigation.observe(3, 9, Some(&target), true),
            NavigationObservation::Superseded
        );
    }
}

#[cfg(test)]
#[path = "operation_receipt_tests.rs"]
mod operation_receipt_tests;
