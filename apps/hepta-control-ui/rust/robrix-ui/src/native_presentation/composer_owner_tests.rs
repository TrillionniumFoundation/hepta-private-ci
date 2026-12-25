use super::NativeChatAvailability;
use super::NativeChatComposition;
use super::NativeConsoleObservation;
use super::OwnedComposition;
use super::poll_original_chat;
use hepta_control_core::chat::ChatWorkspace;
use hepta_control_core::chat_owner::CHAT_OWNER_PROTOCOL;
use hepta_control_core::chat_owner::ChatCapability;
use hepta_control_core::chat_owner::OwnerScope;
use hepta_control_core::chat_owner::OwnerSession;
use hepta_control_core::objective_ui::ObjectiveUiBinding;
use hepta_control_core::objective_ui::ObjectiveUiCommand;
use hepta_control_core::objective_ui::ObjectiveUiError;
use hepta_control_core::objective_ui::ObjectiveUiObservation;
use hepta_control_core::objective_ui::ObjectiveUiPhase;
use hepta_control_core::objective_ui::ObjectiveUiPort;
use hepta_control_core::objective_ui::ObjectiveUiRequest;
use std::cell::Cell;
use std::rc::Rc;
use std::sync::Arc;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct ObjectivePort {
    binding: ObjectiveUiBinding,
    requests: Arc<AtomicUsize>,
    closes: Arc<AtomicUsize>,
}

impl ObjectiveUiPort for ObjectivePort {
    fn binding(&self) -> &ObjectiveUiBinding {
        &self.binding
    }

    fn request(
        &mut self,
        _command: ObjectiveUiCommand,
        presentation_epoch: u64,
        room: u64,
        draft: &str,
    ) -> Result<ObjectiveUiRequest, ObjectiveUiError> {
        if presentation_epoch != self.binding.presentation_epoch
            || room != self.binding.room
            || !self.binding.matches_draft(draft)
        {
            return Err(ObjectiveUiError::Binding);
        }
        self.requests.fetch_add(1, Ordering::SeqCst);
        Ok(ObjectiveUiRequest::Queued)
    }

    fn poll(&mut self) -> Option<ObjectiveUiObservation> {
        Some(ObjectiveUiObservation {
            binding: self.binding.clone(),
            sequence: 1,
            phase: ObjectiveUiPhase::Prepared,
            retained_publication: None,
            can_cancel: true,
            can_refresh: true,
        })
    }

    fn close(&mut self) {
        self.closes.fetch_add(1, Ordering::SeqCst);
    }
}

pub(super) struct ObjectiveFixture {
    pub(super) workspace: ChatWorkspace,
    requests: Arc<AtomicUsize>,
    closes: Arc<AtomicUsize>,
}

pub(super) fn objective_fixture() -> ObjectiveFixture {
    let scope = OwnerScope {
        principal_id: "human:ui-composer-fixture".into(),
        session_id: "session:ui-composer-fixture".into(),
        connection_generation: 1,
        permission_revision: 2,
        agent_id: "agent:ui-composer-fixture".into(),
        agent_generation: 3,
        thread_id: "thread:ui-composer-fixture".into(),
    };
    let mut workspace = ChatWorkspace::default();
    workspace
        .install_owner(
            OwnerSession {
                protocol: CHAT_OWNER_PROTOCOL.into(),
                scope: scope.clone(),
                expires_at_ms: 500_000,
                capabilities: vec![
                    ChatCapability::SubmitSignedText,
                    ChatCapability::ReadDeliveryStatus,
                ],
            },
            1000,
        )
        .unwrap();
    assert!(workspace.edit("retained original draft".into()));
    let requests = Arc::new(AtomicUsize::new(0));
    let closes = Arc::new(AtomicUsize::new(0));
    let binding = ObjectiveUiBinding {
        owner: scope,
        owner_expires_at_ms: 500_000,
        window_id: "ui-composer-fixture".into(),
        window_generation: 1,
        presentation_epoch: workspace.presentation_epoch(),
        room: workspace.active_id(),
        // SHA-256 of this exact fixture draft, for the original binding check.
        draft_sha256: [
            164, 182, 253, 92, 58, 122, 3, 107, 235, 56, 168, 112, 87, 166, 118, 204, 93, 102, 211,
            92, 39, 128, 111, 243, 63, 79, 200, 252, 106, 89, 250, 120,
        ],
    };
    workspace
        .install_objective_owner(
            Box::new(ObjectivePort {
                binding,
                requests: requests.clone(),
                closes: closes.clone(),
            }),
            1000,
        )
        .unwrap();
    assert!(workspace.objective_installed());
    assert!(workspace.objective_can_submit());
    ObjectiveFixture {
        workspace,
        requests,
        closes,
    }
}

struct ChatClient {
    workspace: ChatWorkspace,
    polls: Rc<Cell<usize>>,
    exits: Rc<Cell<usize>>,
}

impl NativeChatComposition for ChatClient {
    fn workspace(&self) -> &ChatWorkspace {
        &self.workspace
    }

    fn workspace_mut(&mut self) -> &mut ChatWorkspace {
        &mut self.workspace
    }

    fn set_waker(&mut self, _waker: Arc<dyn Fn() + Send + Sync>) {}

    fn poll_chat(&mut self) -> NativeChatAvailability {
        self.polls.set(self.polls.get() + 1);
        NativeChatAvailability {
            can_submit: true,
            can_interrupt: true,
            can_load_earlier: true,
            can_load_latest: true,
        }
    }

    fn poll_console(&mut self) -> NativeConsoleObservation {
        NativeConsoleObservation {
            text: String::new(),
            refresh_pending: false,
        }
    }

    fn request_refresh(&mut self) {}

    fn on_ui_exit(&mut self) {
        self.exits.set(self.exits.get() + 1);
    }
}

#[test]
fn original_chat_polling_remains_available_without_an_objective_binding() {
    let polls = Rc::new(Cell::new(0));
    let mut client = ChatClient {
        workspace: ChatWorkspace::default(),
        polls: polls.clone(),
        exits: Rc::new(Cell::new(0)),
    };
    assert_eq!(
        poll_original_chat(&mut client),
        NativeChatAvailability {
            can_submit: true,
            can_interrupt: true,
            can_load_earlier: true,
            can_load_latest: true,
        }
    );
    assert_eq!(polls.get(), 1);
}

#[test]
fn installed_objective_keeps_its_send_owner_and_closes_both_ports_once() {
    let fixture = objective_fixture();
    let requests = fixture.requests.clone();
    let closes = fixture.closes.clone();
    let polls = Rc::new(Cell::new(0));
    let exits = Rc::new(Cell::new(0));
    let mut composition = OwnedComposition::new(Box::new(ChatClient {
        workspace: fixture.workspace,
        polls: polls.clone(),
        exits: exits.clone(),
    }));
    assert_eq!(
        poll_original_chat(composition.inner.as_mut()),
        NativeChatAvailability::default()
    );
    assert_eq!(polls.get(), 0);
    assert!(composition.inner.workspace_mut().request_send());
    assert_eq!(requests.load(Ordering::SeqCst), 1);
    assert_eq!(polls.get(), 0);
    assert_eq!(
        composition.inner.workspace().draft().text,
        "retained original draft"
    );
    composition.exit();
    composition.exit();
    drop(composition);
    assert_eq!(closes.load(Ordering::SeqCst), 1);
    assert_eq!(exits.get(), 1);
}
