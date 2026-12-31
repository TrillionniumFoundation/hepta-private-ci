
// Read the full current state before touching the next byte.
fn max_outside(p: &Law, seen: &[bool;256]) -> usize {
    let mut core = *p;
    for i in 0..256 {
        if seen[i] { core[i] = -1.; }
    }
    route::top(&core)
}
fn main() {
    let mut pipe = std::io::BufReader::new(std::io::stdin().lock());
    let mut sink = std::io::BufWriter::new(std::io::stdout().lock());
    let mut x = State::new();
    let mut z = [[0.;256];M];
    loop {
        x.forecast(&mut z);
        let seen = x.masks().0;
        let order = seen.iter().filter(|&&k| k).count();
        let mut record = [0.;23];
        let mut label = 0usize;
        if order>0 {
            let p = &z[17];
            let best = route::top(p);
            let outsider = max_outside(p,&seen);
            let u:f64 = (0..256).filter(|&i| !seen[i]).map(|i| p[i]).sum();
            assert!(u>0.);
            let (a,b)=(p[best],p[outsider]);
            let threshold = u*(a-b)/(u*(a-b)+b);
            let old = x.full.raw.support(x.clock.hist);
            let loose = route::top(&moved(p,&seen,u,1./16.));
            let h = x.clock.hist;
            let shallow = x.full.kn.predict(h,4);
            let short = x.full.kn.predict(h,2);
            let near = &z[8];
            let suffix = x.full.kn.predict(h,7);
            let pooled = &z[7];
            let guess = max_outside(&shallow,&seen);
            for (k,f) in [a,b,u,threshold,order as f64,old as f64,best as f64,outsider as f64,
                     loose as f64,shallow[best],shallow[outsider],short[best],short[outsider],
                     near[best],near[outsider],suffix[best],suffix[outsider],pooled[best],
                     pooled[outsider],guess as f64,seen[best] as u8 as f64].into_iter().enumerate(){
                record[k]=f;
            }
            label=1;
        }
        let mut y=[0u8;1];
        if pipe.read(&mut y).unwrap()==0 {break;}
        if label==1 {
            record[21]=x.clock.seen as f64;
            record[22]=(!seen[y[0] as usize]) as u8 as f64;
            for value in record {
                sink.write_all(&value.to_le_bytes()).unwrap();
            }
        }
        x.arrival(y[0], &z);
    }
    sink.flush().unwrap();
}
