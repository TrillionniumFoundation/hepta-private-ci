//! Separately versioned MP1 research executable; never a production dispatcher.

fn main() -> std::io::Result<()> {
    codex_hepta_ndu::run_mp1_research_protocol(std::io::stdin().lock(), std::io::stdout().lock())
}
