
// Sampling the current process only. The predictor never sees the measurements.
fn observe(x:&State,w:&Wallet,log:&mut File,time:&std::time::Instant) {
    let now=x.clock.seen;
    let before=time.elapsed().as_micros();
    let rss=std::fs::read_to_string("/proc/self/status").unwrap_or_default();
    let read=|key:&str|rss.lines().find(|l|l.starts_with(key))
        .and_then(|l|l.split_whitespace().nth(1)).and_then(|v|v.parse::<usize>().ok()).unwrap_or(0);
    let mut total=[0usize;5];
    let tables:Vec<_>=x.fixed.iter().chain([&x.near.raw,&x.near.kn,&x.full.raw,&x.full.kn]).collect();
    let mut rows=Vec::new();
    for tab in &tables{
        let a=tab.volume();rows.push(a);
        for i in 0..5{total[i]+=a[i];}
    }
    let inline=std::mem::size_of_val(x)+std::mem::size_of_val(w);
    let queue=x.cache.capacity()*std::mem::size_of::<Event>();
    let end=time.elapsed().as_micros();
    writeln!(log,"{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
        now,before,end,read("VmRSS:"),read("VmHWM:"),inline,queue,
        total[0],total[1],total[2],total[3],total[4],
        rows[8][0],rows[8][1],rows[9][0],rows[9][1],rows[10][0],rows[10][1],rows[11][0],rows[11][1]).unwrap();
}
