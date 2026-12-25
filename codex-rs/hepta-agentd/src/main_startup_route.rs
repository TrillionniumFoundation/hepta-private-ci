//! Select one existing startup parser before it may adopt descriptors.
//! This selector does not authenticate a profile or replace its parser.
use std::ffi::OsStr;
use std::ffi::OsString;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum StartupRoute {
    Current,
    Original,
}

pub(crate) const ORIGINAL_ONLY_FLAGS: &[&str] = &[
    "--q24-initial-deployment-fd",
    "--q24-post-a-deployment-fd",
    "--root-learning-handoff-fd",
    "--root-q24-model-handoff-fd",
    "--root-independent-b-evaluation-handoff-fd",
    "--root-generation-publication-handoff-fd",
    "--root-generation-initial-handoff-fd",
    "--root-historical-task-read-handoff-fd",
    "--root-production-app-server-fd",
    "--android-runtime-server",
    "--android-runtime-environment",
    "--android-original-payload-fd",
    "--android-original-deadline-ns",
    "--notes-literal-deployment-fd",
    "--notes-literal-ui-fd",
    "--notes-session-pidfd",
    "--desktop-production-handoff-fd",
    "--desktop-thread-deployment-fd",
    "--desktop-session-pidfd",
];

pub(crate) fn select_route(arguments: &[OsString]) -> Result<StartupRoute, &'static str> {
    let mut profile = None;
    let mut current_notes_input = false;
    let mut original_input = false;
    for pair in arguments.chunks(2) {
        let flag = &pair[0];
        if flag == "--root-production-profile" {
            if profile.is_some() {
                return Err("duplicate root production profile");
            }
            profile = Some(
                pair.get(1)
                    .ok_or("root production profile requires a value")?
                    .as_os_str(),
            );
        }
        current_notes_input |= flag == "--notes-objective-profile-digest";
        original_input |= flag
            .to_str()
            .is_some_and(|flag| ORIGINAL_ONLY_FLAGS.contains(&flag));
    }
    if profile == Some(OsStr::new("notes-organ-v1")) {
        if original_input {
            return Err("finite Notes and original production inputs cannot be combined");
        }
        Ok(StartupRoute::Current)
    } else if profile.is_some() || original_input {
        if current_notes_input {
            return Err("finite Notes and original production inputs cannot be combined");
        }
        Ok(StartupRoute::Original)
    } else {
        Ok(StartupRoute::Current)
    }
}
