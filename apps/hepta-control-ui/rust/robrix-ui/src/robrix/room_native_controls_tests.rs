use super::*;
use crate::ime_router::ImeRouter;
use crate::native_presentation::NativeChatAvailability;
use crate::native_presentation::NativeChatComposition;
use crate::native_presentation::NativeConsoleObservation;
use crate::native_presentation::NativeNotesView;
use crate::native_presentation::OwnedComposition;
use crate::native_presentation::chat_controls::ChatIntent;
use crate::native_presentation::render::RendererPresentation;
use hepta_control_core::chat_owner::CHAT_OWNER_PROTOCOL;
use hepta_control_core::chat_owner::ChatCapability;
use hepta_control_core::chat_owner::OwnerScope;
use hepta_control_core::chat_owner::OwnerSession;
use hepta_control_core::objective_ui::*;
use makepad_widgets::makepad_draw::cx_draw::CxDraw;
use makepad_widgets::text_input::TextInputAction;
use std::cell::RefCell;
use std::rc::Rc;
use std::sync::Arc;
use std::sync::Mutex;

const DRAFT: &str = "original shared draft";

#[derive(Default)]
struct NativeState {
    availability: NativeChatAvailability,
    notes: Option<NativeNotesView>,
    sends: Vec<(RoomKey, String)>,
    note_writes: Vec<(RoomKey, String)>,
    refuse_send: bool,
}

struct Client {
    workspace: ChatWorkspace,
    state: Rc<RefCell<NativeState>>,
}

// These are recording UI ports, not authentication, effect or runtime fixtures.
impl NativeChatComposition for Client {
    fn workspace(&self) -> &ChatWorkspace {
        &self.workspace
    }
    fn workspace_mut(&mut self) -> &mut ChatWorkspace {
        &mut self.workspace
    }
    fn set_waker(&mut self, _: Arc<dyn Fn() + Send + Sync>) {}
    fn poll_console(&mut self) -> NativeConsoleObservation {
        NativeConsoleObservation {
            text: String::new(),
            refresh_pending: false,
        }
    }
    fn request_refresh(&mut self) {}
    fn on_ui_exit(&mut self) {}
    fn poll_chat(&mut self) -> NativeChatAvailability {
        self.state.borrow().availability
    }
    fn request_send(&mut self, room: RoomKey) -> Result<(), String> {
        let mut state = self.state.borrow_mut();
        state
            .sends
            .push((room, self.workspace.draft().text.clone()));
        if state.refuse_send {
            Err("Original host refused; draft retained".into())
        } else {
            Ok(())
        }
    }
    fn notes_view(&self) -> Option<NativeNotesView> {
        self.state.borrow().notes.clone()
    }
    fn request_write_note(&mut self, room: RoomKey) -> Result<(), String> {
        self.state
            .borrow_mut()
            .note_writes
            .push((room, self.workspace.draft().text.clone()));
        Ok(())
    }
}

struct ObjectiveState {
    commands: Vec<ObjectiveUiCommand>,
    phase: ObjectiveUiPhase,
    sequence: u64,
}

struct ObjectivePort {
    binding: ObjectiveUiBinding,
    state: Arc<Mutex<ObjectiveState>>,
}

impl ObjectiveUiPort for ObjectivePort {
    fn binding(&self) -> &ObjectiveUiBinding {
        &self.binding
    }
    fn request(
        &mut self,
        command: ObjectiveUiCommand,
        epoch: u64,
        room: u64,
        draft: &str,
    ) -> Result<ObjectiveUiRequest, ObjectiveUiError> {
        if epoch != self.binding.presentation_epoch
            || room != self.binding.room
            || !self.binding.matches_draft(draft)
        {
            return Err(ObjectiveUiError::Binding);
        }
        let mut state = self.state.lock().expect("objective recorder");
        state.commands.push(command);
        match command {
            ObjectiveUiCommand::Submit if state.phase == ObjectiveUiPhase::Prepared => {
                state.phase = ObjectiveUiPhase::Unknown;
                Ok(ObjectiveUiRequest::Queued)
            }
            ObjectiveUiCommand::Submit => Err(ObjectiveUiError::Busy),
            ObjectiveUiCommand::Cancel | ObjectiveUiCommand::Refresh => {
                Ok(ObjectiveUiRequest::Existing)
            }
        }
    }
    fn poll(&mut self) -> Option<ObjectiveUiObservation> {
        let mut state = self.state.lock().expect("objective recorder");
        state.sequence += 1;
        Some(ObjectiveUiObservation {
            binding: self.binding.clone(),
            sequence: state.sequence,
            phase: state.phase,
            retained_publication: None,
            can_cancel: true,
            can_refresh: true,
        })
    }
    fn close(&mut self) {}
}

fn owner_scope() -> OwnerScope {
    OwnerScope {
        principal_id: "human:original".into(),
        session_id: "session:original".into(),
        connection_generation: 1,
        permission_revision: 1,
        agent_id: "agent:original".into(),
        agent_generation: 1,
        thread_id: "thread:original".into(),
    }
}

// Use the production RoomScreen/SDK draw and original ImeRouter, with no window
// loop or fabricated owner terminal event. The coalesced SDK action batch is
// explicit so click and Return in the same event cannot accidentally send twice.
struct Surface {
    cx: Cx,
    root: WidgetRef,
    composition: OwnedComposition,
    native: Rc<RefCell<NativeState>>,
    renderer: RendererPresentation,
    router: ImeRouter,
    pass: DrawPass,
    draw_list: DrawList2d,
}

impl Surface {
    fn new() -> Self {
        let mut cx = Cx::new(Box::new(|_, _| {}));
        cx.init_cx_os();
        let root = cx.with_vm(|vm| {
            <crate::app::App as AppMain>::script_mod(vm);
            let value = vm.eval(makepad_widgets::makepad_script::script! {
                use mod.prelude.widgets.*
                use mod.widgets.*
                RoomScreen {}
            });
            WidgetRef::script_from_value(vm, value)
        });
        let mut workspace = ChatWorkspace::default();
        workspace
            .install_owner(
                OwnerSession {
                    protocol: CHAT_OWNER_PROTOCOL.into(),
                    scope: owner_scope(),
                    expires_at_ms: 100_000,
                    capabilities: vec![
                        ChatCapability::SubmitSignedText,
                        ChatCapability::ReadDeliveryStatus,
                    ],
                },
                1000,
            )
            .expect("install recording context");
        assert!(workspace.edit(DRAFT.into()));
        let native = Rc::new(RefCell::new(NativeState::default()));
        let composition = OwnedComposition::new(Box::new(Client {
            workspace,
            state: Rc::clone(&native),
        }));
        let pass = DrawPass::new(&mut cx);
        pass.set_size(&mut cx, dvec2(640.0, 800.0));
        let draw_list = DrawList2d::new(&mut cx);
        let mut surface = Self {
            cx,
            root,
            composition,
            native,
            renderer: RendererPresentation::default(),
            router: ImeRouter::default(),
            pass,
            draw_list,
        };
        surface.refresh();
        surface
    }
    fn workspace(&self) -> &ChatWorkspace {
        self.composition.inner.workspace()
    }
    fn room(&self) -> RoomKey {
        RoomKey {
            epoch: self.workspace().presentation_epoch(),
            local_id: self.workspace().active_id(),
        }
    }
    fn install_objective(&mut self) -> Arc<Mutex<ObjectiveState>> {
        let state = Arc::new(Mutex::new(ObjectiveState {
            commands: Vec::new(),
            phase: ObjectiveUiPhase::Prepared,
            sequence: 0,
        }));
        let room = self.room();
        let port = ObjectivePort {
            binding: ObjectiveUiBinding {
                owner: owner_scope(),
                owner_expires_at_ms: 100_000,
                window_id: "window:original".into(),
                window_generation: 1,
                presentation_epoch: room.epoch,
                room: room.local_id,
                // SHA-256 of the exact DRAFT bytes, not an authority token.
                draft_sha256: DRAFT_SHA256,
            },
            state: Arc::clone(&state),
        };
        self.composition
            .inner
            .workspace_mut()
            .install_objective_owner(Box::new(port), 1000)
            .expect("install exact original presentation binding");
        self.refresh();
        state
    }
    fn refresh(&mut self) {
        self.renderer.after_event(
            &mut self.cx,
            &self.root,
            &Event::Signal,
            &mut self.composition,
        );
        self.draw();
    }
    fn draw(&mut self) {
        let event = DrawEvent::default();
        let mut draw = CxDraw::new(&mut self.cx, &event);
        let mut cx = Cx2d::new(&mut draw);
        cx.begin_pass(&self.pass, None);
        self.draw_list.begin_always(&mut cx);
        cx.begin_root_turtle(dvec2(640.0, 800.0), Layout::flow_down());
        self.root.draw_all(
            &mut cx,
            &mut Scope::with_data(self.composition.inner.workspace_mut()),
        );
        cx.end_pass_sized_turtle();
        self.draw_list.end(&mut cx);
        cx.end_pass(&self.pass);
    }
    fn send_batch(&mut self) -> Event {
        let button = self.root.button(&self.cx, ids!(send_message_button));
        let input = self.root.text_input(&self.cx, ids!(message_input));
        Event::Actions(self.cx.capture_actions(|cx| {
            cx.widget_action(
                button.widget_uid(),
                ButtonAction::Clicked(KeyModifiers::default()),
            );
            cx.widget_action(
                input.widget_uid(),
                TextInputAction::Returned(DRAFT.into(), KeyModifiers::default()),
            );
        }))
    }
    fn click(&mut self, ids: &[LiveId]) -> Event {
        let button = self.root.button(&self.cx, ids);
        Event::Actions(self.cx.capture_actions(|cx| {
            cx.widget_action(
                button.widget_uid(),
                ButtonAction::Clicked(KeyModifiers::default()),
            );
        }))
    }
    fn widget_dispatch(&mut self, event: &Event) -> ActionsBuf {
        self.cx.capture_actions(|cx| {
            self.router.dispatch(
                cx,
                &self.root,
                event,
                self.composition.inner.workspace_mut(),
            );
        })
    }
    fn deliver(&mut self, event: &Event) -> usize {
        let emitted = self.widget_dispatch(event);
        let submitted = emitted
            .iter()
            .filter(|a| {
                matches!(
                    a.as_widget_action().cast::<ChatIntent>(),
                    ChatIntent::Submit(_)
                )
            })
            .count();
        self.renderer
            .after_event(&mut self.cx, &self.root, event, &mut self.composition);
        if !emitted.is_empty() {
            let next = Event::Actions(emitted);
            assert!(self.widget_dispatch(&next).is_empty());
            self.renderer
                .after_event(&mut self.cx, &self.root, &next, &mut self.composition);
        }
        self.draw();
        submitted
    }
    fn send_enabled(&self) -> bool {
        self.root
            .button(&self.cx, ids!(send_message_button))
            .borrow()
            .expect("real Send widget")
            .enabled()
    }
    fn visible_snapshot(&self) -> String {
        let mut rows = vec![format!("draft: {}", self.workspace().draft().text)];
        for (name, path) in [
            ("objective", ids!(objective_controls)),
            ("notes", ids!(original_notes)),
            ("approval", ids!(original_approval)),
            ("history", ids!(history_navigation)),
        ] {
            rows.push(format!(
                "{name}: visible={}",
                self.root.widget(&self.cx, path).visible()
            ));
        }
        for (name, path) in [
            ("send", ids!(send_message_button)),
            ("cancel", ids!(objective_cancel)),
            ("refresh", ids!(objective_refresh)),
            ("stop", ids!(interrupt_message_button)),
            ("notes_write", ids!(original_notes_write)),
            ("notes_refresh", ids!(original_notes_refresh)),
            ("notes_cancel", ids!(original_notes_cancel)),
        ] {
            let widget = self.root.widget(&self.cx, path);
            let enabled = widget.as_button().borrow().expect("real control").enabled();
            rows.push(format!(
                "{name}: visible={} enabled={enabled} text={}",
                widget.visible(),
                widget.text()
            ));
        }
        rows.push(format!(
            "notes_status: {}",
            self.root
                .widget(&self.cx, ids!(original_notes_status))
                .text()
        ));
        rows.join("\n")
    }
}

// Filled from hashlib.sha256(DRAFT.encode()).digest() by the packet builder;
// the complete bytes are checked again before sealing the source proposal.
const DRAFT_SHA256: [u8; 32] = [
    202, 24, 237, 211, 39, 88, 31, 215, 63, 90, 43, 94, 120, 241, 126, 126, 28, 17, 67, 19, 139,
    156, 108, 215, 190, 86, 154, 241, 16, 172, 245, 213,
];

#[test]
fn objective_send_stays_enabled_without_native_permission_and_refusal_never_falls_back() {
    let mut surface = Surface::new();
    let objective = surface.install_objective();
    assert!(surface.send_enabled());
    let prepared = surface.visible_snapshot();
    surface.native.borrow_mut().availability.can_submit = true;
    surface.refresh();
    let event = surface.send_batch();
    assert_eq!(surface.deliver(&event), 0);
    assert_eq!(
        objective.lock().expect("recorder").commands,
        vec![ObjectiveUiCommand::Submit]
    );
    assert!(surface.native.borrow().sends.is_empty());
    assert!(!surface.send_enabled());
    let unknown = surface.visible_snapshot();
    let event = surface.send_batch();
    assert_eq!(surface.deliver(&event), 0);
    assert_eq!(
        objective.lock().expect("recorder").commands,
        vec![ObjectiveUiCommand::Submit, ObjectiveUiCommand::Submit]
    );
    assert!(surface.native.borrow().sends.is_empty());
    assert_eq!(surface.workspace().draft().text, DRAFT);
    assert_eq!(
        surface.workspace().presentation_note.as_deref(),
        Some(ObjectiveUiError::Busy.label())
    );
    let cancel = surface.click(ids!(objective_cancel));
    surface.deliver(&cancel);
    let refresh = surface.click(ids!(objective_refresh));
    surface.deliver(&refresh);
    assert_eq!(
        objective.lock().expect("recorder").commands,
        vec![
            ObjectiveUiCommand::Submit,
            ObjectiveUiCommand::Submit,
            ObjectiveUiCommand::Cancel,
            ObjectiveUiCommand::Refresh
        ]
    );
    insta::assert_snapshot!(
        "native_objective_send_controls",
        format!("prepared\n{prepared}\n\nunknown\n{unknown}")
    );
}

#[test]
fn one_native_click_and_return_batch_reaches_the_original_host_only_once() {
    let mut surface = Surface::new();
    surface.native.borrow_mut().availability.can_submit = true;
    surface.native.borrow_mut().refuse_send = true;
    surface.refresh();
    assert!(surface.send_enabled());
    let room = surface.room();
    let event = surface.send_batch();
    assert_eq!(surface.deliver(&event), 1);
    assert_eq!(surface.native.borrow().sends, vec![(room, DRAFT.into())]);
    assert_eq!(surface.workspace().draft().text, DRAFT);
    assert_eq!(
        surface.workspace().draft().status,
        ComposeStatus::LocalDraft
    );
    assert_eq!(
        surface.workspace().presentation_note.as_deref(),
        Some("Original host refused; draft retained")
    );
}

#[test]
fn newly_installed_objective_fences_an_already_emitted_native_submit() {
    let mut surface = Surface::new();
    surface.native.borrow_mut().availability.can_submit = true;
    surface.refresh();
    let event = surface.send_batch();
    let pending = surface.widget_dispatch(&event);
    assert_eq!(
        pending
            .iter()
            .filter(|a| matches!(
                a.as_widget_action().cast::<ChatIntent>(),
                ChatIntent::Submit(_)
            ))
            .count(),
        1
    );
    let objective = surface.install_objective();
    surface.deliver(&Event::Actions(pending));
    assert!(surface.native.borrow().sends.is_empty());
    assert!(objective.lock().expect("recorder").commands.is_empty());
    assert_eq!(surface.workspace().draft().text, DRAFT);
}

#[test]
fn notes_controls_share_the_original_draft_without_dispatching_objective_or_chat() {
    let mut surface = Surface::new();
    let objective = surface.install_objective();
    surface.native.borrow_mut().availability.can_submit = true;
    surface.native.borrow_mut().notes = Some(NativeNotesView {
        status: "Original Notes result unknown".into(),
        can_write: true,
        can_refresh: true,
        can_cancel: false,
    });
    surface.refresh();
    insta::assert_snapshot!(
        "native_objective_and_notes_controls",
        surface.visible_snapshot()
    );
    let room = surface.room();
    let write = surface.click(ids!(original_notes_write));
    assert_eq!(surface.deliver(&write), 0);
    assert_eq!(
        surface.native.borrow().note_writes,
        vec![(room, DRAFT.into())]
    );
    assert!(surface.native.borrow().sends.is_empty());
    assert!(objective.lock().expect("recorder").commands.is_empty());
    assert_eq!(surface.workspace().draft().text, DRAFT);
    assert_eq!(
        surface
            .native
            .borrow()
            .notes
            .as_ref()
            .expect("Notes view")
            .status,
        "Original Notes result unknown"
    );
}
