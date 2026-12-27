//! Multiple independent heads consume one shared feature artifact per query.
#[path = "support/head_ridge.rs"]
pub mod support;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let request = support::read_request(std::io::stdin())?;
    println!("{}", support::run_batch(request)?);
    Ok(())
}
