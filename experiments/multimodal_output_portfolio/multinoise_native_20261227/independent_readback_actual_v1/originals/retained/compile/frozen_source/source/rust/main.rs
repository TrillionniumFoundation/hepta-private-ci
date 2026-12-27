//! Standalone std-only reference worker. No HIA or existing worker is modified.
#![forbid(unsafe_code)]
mod c0;
mod dyadic;
mod json;
mod protocol;
mod sha256;
#[cfg(test)] mod tests;

fn main(){
    if std::env::args_os().len()!=1{eprintln!("NoArguments");std::process::exit(2);}
    let source=option_env!("NDU_MULTINOISE_SOURCE_SHA256").unwrap_or("");
    let profile=option_env!("NDU_MULTINOISE_PROFILE_SHA256").unwrap_or("");
    if let Err(error)=protocol::run(std::io::stdin().lock(),std::io::stdout().lock(),source,profile){
        eprintln!("ndu.multinoise.reference.v1: {error}");std::process::exit(1);
    }
}
