use std::io::Read;
use std::io::Write;

fn main() {
    let mut input = String::new();
    std::io::stdin().read_to_string(&mut input).unwrap();
    let cases: Vec<serde_json::Value> = serde_json::from_str(&input).unwrap();
    let results: Vec<_> = cases
        .iter()
        .map(codex_hepta_neuron::sparse::qualification_probe::evaluate)
        .collect();
    std::io::stdout()
        .write_all(serde_json::to_string(&results).unwrap().as_bytes())
        .unwrap();
}
