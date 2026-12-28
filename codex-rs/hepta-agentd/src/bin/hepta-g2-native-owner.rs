//! Actual bounded G2 owner entry. The kernel, original Root and original
//! Supervisor assign roles and generations; argv and JSON never assign them.

#[cfg(target_os = "linux")]
#[path = "../native_g2_entry/mod.rs"]
mod native;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    #[cfg(target_os = "linux")]
    // SAFETY: this is an entry for an independently qualified original G2
    // kernel/loader, not an ordinary Linux executable admission path. The exact
    // loader mapping and device ABI are external build/deployment prerequisites;
    // bootstrap contents and QueryAbi must never be used to infer them. No
    // source-only or unit-test result qualifies invocation of this unsafe entry.
    return unsafe { native::run_from_native_loader() };
    #[cfg(not(target_os = "linux"))]
    Err("the original G2 kernel entry requires Linux ABI".into())
}
