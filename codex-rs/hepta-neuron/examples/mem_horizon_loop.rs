//! Linux-only native closed-loop qualification example; no default deployment.

#[cfg(target_os = "linux")]
#[path = "mem_horizon_loop/driver.rs"]
mod driver;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    #[cfg(target_os = "linux")]
    {
        driver::run()
    }
    #[cfg(not(target_os = "linux"))]
    {
        Err(
            "mem_horizon_loop requires the frozen Linux CLOCK_MONOTONIC / native ABI profile"
                .into(),
        )
    }
}
