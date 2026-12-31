
fn main(){
    let mut source=std::io::BufReader::new(std::io::stdin().lock());
    let mut sink=std::io::BufWriter::new(std::io::stdout().lock());
    let mut s=State::new();
    let mut old=Funds{nll:1.,brier:1.};
    let mut z=[[0.;256];M];
    loop{
        s.forecast(&mut z);
        let seen=s.masks().0;
        let p=&z[17];
        let i=route::top(p);
        let base=Proposal::new(p,&seen,&old);
        let b=&base.laws[2];
        let mut row=[0.;26];
        let mut variant=None;
        if seen[i] && seen.contains(&false){
            let z4=s.full.kn.predict(s.clock.hist,4);
            let z2=s.full.kn.predict(s.clock.hist,2);
            let z7=s.full.kn.predict(s.clock.hist,7);
            let best=|a:&Law|route::top(&std::array::from_fn::<_,256,_>(|k| if seen[k]{-1.}else{a[k]}));
            let j=best(p);
            let pool=route::top(&z[7]);
            let gap=p[i]-p[j];
            let threshold=gap/(gap+p[j]/base.u);
            let cand=project(b,i,j,true).law;
            row[..21].copy_from_slice(&[
                s.clock.seen as f64,i as f64,j as f64,pool as f64,threshold,b[j]/b[i],b[i],base.u,
                z2[j]/z2[i],z4[j]/z4[i],z7[j]/z7[i],z[8][j]/z[8][i],z[7][j]/z[7][i],
                s.full.raw.support(s.clock.hist) as f64,seen.iter().filter(|&&x|x).count() as f64,
                best(&z2) as f64,best(&z4) as f64,best(&z7) as f64,
                best(&z[7]) as f64,best(&z[8]) as f64,seen[pool] as u8 as f64
            ]);
            variant=Some(cand);
        }
        let mut y=[0;1];
        if source.read(&mut y).unwrap()==0{break;}
        let k=y[0] as usize;
        let(f,g,_)=metric(p,k);
        let (l,h,_)=metric(b,k);
        old.observe((f,g),(l,h));
        if let Some(q)=variant{
            let (dl,dh,_)=metric(&q,k);
            row[21]=dl-l;row[22]=dh-h;
            row[23]=k as f64;row[24]=seen[k] as u8 as f64;
            row[25]=z[7][k];
            for x in row{sink.write_all(&x.to_le_bytes()).unwrap();}
        }
        s.arrival(y[0],&z);
    }
    sink.flush().unwrap();
}
