//! Native activation from actual kernel roles and original persistent owners.
mod activation;
mod boot;
mod boundary;
mod command_runtime;
mod cycle;
mod evidence;
mod ipc;
mod native_observer;
mod owner;
mod paths;
mod provision;
mod recovery;
mod recovery_process;
mod recovery_registration;
mod root;
mod socket_publication;
mod startup_error;
mod supervisor;
mod workload;

/// Run only as the original, independently qualified native initial image.
///
/// # Safety
/// The caller must establish Boot::read_from_native_loader's initial mapping
/// premise and Boot::open_native_control's exact device ABI premises before
/// invocation. This function neither discovers nor grants those premises.
/// Ordinary Linux execution and copied QueryAbi/role data are not admission.
pub(super) unsafe fn run_from_native_loader() -> Result<(), Box<dyn std::error::Error>> {
    // SAFETY: the caller supplied the original loader mapping premise.
    let boot = unsafe { boot::Boot::read_from_native_loader()? };
    match boot.role {
        boot::Role::Root => {
            // SAFETY: the caller supplied the fixed native device ABI premises.
            let control = unsafe { boot.open_native_control()? };
            root::run(boot, control)
        }
        boot::Role::Manager | boot::Role::Recovery => {
            let role = if boot.role == boot::Role::Manager {
                "manager"
            } else {
                "recovery"
            };
            // SAFETY: the caller supplied the fixed native device ABI premises.
            let control = unsafe { boot.open_native_control()? };
            owner::run(
                boot,
                control.into_process_file(),
                &activation::path(role, "launch"),
                &activation::path(role, "requests"),
            )
        }
        boot::Role::Workload => workload::run(boot),
    }
}
