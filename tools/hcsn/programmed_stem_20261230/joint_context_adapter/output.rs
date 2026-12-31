// The two forecast objects, their metrics and update paths are the sealed ones.
use std::{mem::size_of, time::Instant};
fn rss(field: &str) -> u64 {
    std::fs::read_to_string("/proc/self/status")
        .ok()
        .and_then(|raw| {
            raw.lines()
                .find(|line| line.starts_with(field))
                .and_then(|line| line.split_whitespace().nth(1))
                .and_then(|s| s.parse::<u64>().ok())
        })
        .unwrap_or(0)
}
struct Costs {
    start: Instant,
    init_ns: u128,
    forecast_ns: u128,
    observe_ns: u128,
    profile_ns: u128,
}
fn sample(x: &State, w: &Extra, u: &Updates, t: &mut Costs) {
    let mark = Instant::now();
    let other = [&x.near.raw, &x.near.kn, &x.full.raw, &x.full.kn];
    let rows: Vec<_> = x
        .fixed
        .iter()
        .chain(other)
        .map(|r| r.observed_shape())
        .collect();
    let active: usize = u.pointers.tables.iter().map(|m| m.len()).sum();
    let capacity: usize = u.pointers.tables.iter().map(|m| m.capacity()).sum();
    let pointer = [
        size_of::<Updates>(),
        u.pointers.ring.capacity(),
        size_of::<Context>(),
        active,
        capacity,
        size_of::<(Context, (usize, u8))>(),
    ];
    let mem = [
        size_of::<Extra>(),
        w.fields.records.len(),
        w.fields.records.capacity(),
        w.fields.tokens.len(),
        w.fields.tokens.capacity(),
        size_of::<Chunk>(),
        w.window.pairs.len(),
        w.window.pairs.capacity(),
        size_of::<Pair>(),
        w.window.dict.len(),
        w.window.dict.capacity(),
        size_of::<(u64, (usize, u8))>(),
    ];
    let base = [
        size_of::<State>(),
        x.fixed.capacity(),
        size_of::<Table>(),
        x.cache.len(),
        x.cache.capacity(),
        size_of::<Event>(),
        x.route.recent_capacity(),
        size_of::<[f64; 10]>(),
        size_of::<Kernel>(),
    ];
    let resident = rss("VmRSS:");
    let peak = rss("VmHWM:");
    t.profile_ns += mark.elapsed().as_nanos();
    eprintln!(
        "{{\"seen\":{},\"elapsed_ns\":{},\"init_ns\":{},\"forecast_ns\":{},\"observe_ns\":{},\"profile_ns\":{},\"rss_kib\":{},\"peak_kib\":{},\"state\":{:?},\"copy\":{:?},\"suffix\":{:?},\"tables\":{:?}}}",
        x.clock.seen,
        t.start.elapsed().as_nanos(),
        t.init_ns,
        t.forecast_ns,
        t.observe_ns,
        t.profile_ns,
        resident,
        peak,
        base,
        mem,
        pointer,
        rows
    );
}
fn main() {
    let start = Instant::now();
    let mode = std::env::args().nth(1).unwrap_or_else(|| "both".into());
    assert!(matches!(mode.as_str(), "fusion" | "share10" | "both"));
    let mut src = std::io::stdin().lock();
    let mut dst = std::io::stdout().lock();
    let mut x = State::new();
    let mut extra = Extra::new();
    let mut u = Updates::new();
    let kernel = Kernel::new();
    let mut meter = Meter::default();
    let mut t = Costs {
        start,
        init_ns: start.elapsed().as_nanos(),
        forecast_ns: 0,
        observe_ns: 0,
        profile_ns: 0,
    };
    loop {
        let now = Instant::now();
        let forecast = Pending::forecast(&x, &extra, &kernel, &mut meter);
        let offered = Offers::new(&u, &forecast);
        t.forecast_ns += now.elapsed().as_nanos();
        let n = x.clock.seen;
        let checkpoint =
            matches!(n, 0 | 2048 | 4096 | 6144 | 8192) || (n > 8192 && n.is_power_of_two());
        if checkpoint {
            sample(&x, &extra, &u, &mut t);
        }
        let mut data = [0u8; 4096];
        let mut end = 0;
        for (name, dist) in [("share10", &forecast.laws[0]), ("fusion", &offered.laws[6])] {
            if mode != "both" && mode != name {
                continue;
            }
            for v in dist {
                data[end..end + 8].copy_from_slice(&v.to_le_bytes());
                end += 8;
            }
        }
        if let Err(e) = dst.write_all(&data[..end]).and_then(|_| dst.flush()) {
            if e.kind() == std::io::ErrorKind::BrokenPipe {
                return;
            }
            panic!("probability output failed");
        }
        let mut next = [0u8; 1];
        if src.read(&mut next).unwrap() == 0 {
            if !checkpoint {
                sample(&x, &extra, &u, &mut t);
            }
            break;
        }
        let now = Instant::now();
        let (init, _) = forecast.settle(&mut x, &mut extra, next[0], &mut meter);
        let mut row = [0.; SIZE];
        row[..WIDTH].copy_from_slice(&init);
        offered.update(&mut u, &forecast, next[0], &mut row);
        t.observe_ns += now.elapsed().as_nanos();
    }
}
