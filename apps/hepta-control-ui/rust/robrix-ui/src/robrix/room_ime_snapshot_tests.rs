//! Deterministic display projection from the original RoomScreen/SDK path.
//! Expected snapshots must be generated and reviewed on the actual profile.
use super::*;

fn display(surface: &Surface) -> String {
    format!(
        "editor={:?}\ndraft={:?}\ntitle={:?}\neditor_composing={}\nworkspace_composing={}\nstatus={:?}",
        surface.input.text(),
        surface.workspace.draft().text,
        surface.workspace.draft().title,
        surface.input.is_composing(),
        surface.workspace.composing,
        surface.workspace.draft().status,
    )
}

#[test]
fn original_ime_preview_commit_and_cancel_preserve_the_displayed_draft() {
    let mut surface = Surface::new("base ");
    let initial = display(&surface);
    surface.ime("base 中文🚀", ImePhase::Preview(5..8));
    surface.draw();
    let preview = display(&surface);
    surface.ime("base 中文🚀", ImePhase::Commit("中文🚀"));
    surface.draw();
    let committed = display(&surface);
    surface.ime("base 中文🚀临时", ImePhase::Preview(8..10));
    surface.draw();
    surface.ime("base 中文🚀", ImePhase::Cancel);
    surface.draw();
    let cancelled = display(&surface);
    assert_eq!(surface.workspace.draft().text, "base 中文🚀");
    assert_eq!(surface.input.text(), "base 中文🚀");
    assert_eq!(cancelled, committed);
    insta::assert_snapshot!(
        "original_ime_draft_display",
        format!(
            "INITIAL\n{initial}\nPREVIEW\n{preview}\nCOMMITTED\n{committed}\nCANCELLED\n{cancelled}"
        )
    );
}
