#![forbid(unsafe_code)]
mod bank;
mod closure;
mod genesis;
mod planes;
use bank::*;
use serde_json::json;
fn main() {
    let b = Bank::read();
    let result = match std::env::args().nth(1).as_deref() {
        Some("create") => json!({"temporal":genesis::first(&b),"kernels":planes::mixed(&b,false)}),
        Some("resume") => json!({"temporal":genesis::cold(&b),"kernels":planes::mixed(&b,true)}),
        Some("inspect") => genesis::inspect(&b),
        _ => panic!("mode"),
    };
    println!("{result}");
}
