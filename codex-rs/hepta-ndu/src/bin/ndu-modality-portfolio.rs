//! Separately versioned MP1 research executable; never a production dispatcher.

use std::io;

fn main() -> io::Result<()> {
    codex_hepta_ndu::run_modality_portfolio_protocol(io::stdin().lock(), io::stdout().lock())
}
