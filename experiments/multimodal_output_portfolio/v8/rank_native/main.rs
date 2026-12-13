//! One ASCII request per line, one JSON response per line. See README.md.
#![forbid(unsafe_code)]
mod gradient;
mod solver;
use solver::{Table, bounds, combinations, screen, sweep};
use std::io::{self, BufRead, Write};
use std::str::SplitAsciiWhitespace;
use std::time::Instant;

type Outcome<T> = Result<T, &'static str>;

struct Parser<'a>(SplitAsciiWhitespace<'a>);

impl<'a> Parser<'a> {
    fn word(&mut self) -> Outcome<&'a str> {
        self.0.next().ok_or("missing field")
    }
    fn int(&mut self, lo: usize, hi: usize) -> Outcome<usize> {
        self.word()?
            .parse::<usize>()
            .ok()
            .filter(|v| (lo..=hi).contains(v))
            .ok_or("integer domain")
    }
    fn number(&mut self) -> Outcome<f64> {
        self.word()?
            .parse::<f64>()
            .ok()
            .filter(|x| x.is_finite() && x.abs() <= 1e100)
            .ok_or("float domain")
    }
    fn probability(&mut self) -> Outcome<f64> {
        let v = self.number()?;
        if !(0.0..=1.0).contains(&v) {
            return Err("probability domain");
        }
        Ok(v)
    }
    fn end(&mut self) -> Outcome<()> {
        if self.0.next().is_some() {
            Err("extra fields")
        } else {
            Ok(())
        }
    }
}

fn process(line: &str) -> Outcome<String> {
    let mut input = Parser(line.split_ascii_whitespace());
    let command = input.word()?;
    let n = input.int(1, 16)?;
    if command == "SWEEP" {
        let h = input.int(1, n)?;
        let k = input.int(1, h)?;
        let mut gain = vec![[0.; 2]; n];
        for x in gain.iter_mut().flatten() {
            *x = input.number()?;
        }
        let prob = (0..n)
            .map(|_| input.probability())
            .collect::<Outcome<Vec<_>>>()?;
        input.end()?;
        let now = Instant::now();
        let sets = combinations(n, h);
        let result = sweep(&gain, &prob, &sets, k);
        let ns = now.elapsed().as_nanos();
        return Ok(format!(r#"{{"ns":{ns},"values":{result:?}}}"#));
    }
    if !matches!(command, "BOUND" | "SOLVE" | "ALL" | "GRAD") {
        return Err("unknown command");
    }
    let h = input.int(4, n.min(8))?;
    let cap = input.int(4, 1220)?;
    let limit = input.int(1, 12870)?;
    let len = input.int(1, 64)?;
    let prices = (0..len)
        .map(|_| input.number())
        .collect::<Outcome<Vec<_>>>()?;
    if prices.iter().any(|&v| v < 0.) {
        return Err("negative price");
    }
    let mut t = Table {
        n,
        h,
        cap,
        ..Default::default()
    };
    for x in &mut t.e[..n] {
        *x = input.number()?;
    }
    for x in t.m[..n].iter_mut().flatten() {
        *x = input.number()?;
    }
    for x in t.l[..n].iter_mut().flatten().flatten().flatten() {
        *x = input.number()?;
    }
    for x in &mut t.p[..n] {
        *x = input.probability()?;
    }
    for x in t.q[..n].iter_mut().flatten() {
        *x = input.probability()?;
    }
    input.end()?;
    let start = Instant::now();
    if command == "BOUND" {
        let b = bounds(&t, &prices);
        let ns = start.elapsed().as_nanos();
        return Ok(format!(
            r#"{{"ns":{ns},"base":{:?},"lower":{:?}}}"#,
            b.base, b.lower
        ));
    }
    let p = screen(&t, &prices, limit, command == "ALL");
    if command == "GRAD" {
        let t0 = Instant::now();
        let g = gradient::active(&t, &p);
        let grad_ns = t0.elapsed().as_nanos();
        let ns = start.elapsed().as_nanos();
        return Ok(format!(
            r#"{{"ns":{ns},"grad_ns":{grad_ns},"S":{:?},"finished":{},"value":{:?},"gradient":[{:?},{:?},{:?},{:?},{:?}]}}"#,
            p.first,
            p.finished,
            p.value,
            &g.e[..n],
            &g.m[..n],
            &g.l[..n],
            &g.p[..n],
            &g.q[..n]
        ));
    }
    let ns = start.elapsed().as_nanos();
    Ok(format!(
        r#"{{"ns":{ns},"S":{:?},"value":{:?},"lower":{:?},"first_bound":{:?},"considered":{},"T_count":{},"finished":{},"best_gap":{:?},"tolerance":{:?},"T":{:?},"actions":{:?}}}"#,
        p.first,
        p.value,
        p.lower,
        p.first_bound,
        p.considered,
        p.computed,
        p.finished,
        p.value - p.lower,
        p.tol,
        p.middle,
        p.actions
    ))
}

fn main() -> io::Result<()> {
    let mut out = io::stdout().lock();
    for input in io::stdin().lock().lines() {
        let line = input?;
        let reply = if line.len() > 65536 {
            Err("oversized request")
        } else {
            process(&line)
        };
        match reply {
            Ok(json) => writeln!(out, "{json}")?,
            Err(reason) => writeln!(out, r#"{{"error":"{reason}"}}"#)?,
        }
        out.flush()?;
    }
    Ok(())
}
