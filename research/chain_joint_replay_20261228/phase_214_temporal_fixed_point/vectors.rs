mod trace;
use std::io::{self, BufRead};
use trace::FineTrace;

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut p = line.split_whitespace();
        let tau = p.next().unwrap().parse().unwrap();
        let old = p.next().unwrap().parse().unwrap();
        let mut z = FineTrace::resume(tau, 0, vec![old]).unwrap();
        let mut now = 0u64;
        while let Some(h) = p.next() {
            now = now.checked_add(h.parse::<u64>().unwrap()).unwrap();
            let drive = p.next().unwrap().parse().unwrap();
            z.advance(now, &[drive]).unwrap();
            println!("{} {}", z.snapshot().2[0], z.projected()[0]);
        }
    }
}
