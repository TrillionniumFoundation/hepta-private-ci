//! Native moments -> ridge -> Q24 head qualification on supplied fixed features.
#[path = "support/head_ridge.rs"]
pub mod support;

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let request = support::read_request(std::io::stdin())?;
    println!("{}", support::run_single(request)?);
    Ok(())
}
