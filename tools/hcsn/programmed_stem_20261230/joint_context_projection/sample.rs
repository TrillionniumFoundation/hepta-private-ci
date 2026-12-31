
fn main(){
    let mut source=std::io::BufReader::new(std::io::stdin().lock());
    let mut sink=std::io::BufWriter::new(std::io::stdout().lock());
    let mut s=State::new();
    let mut old=Funds{nll:1.,brier:1.};
    let mut z=[[0.;256];M];
    loop{
        s.forecast(&mut z);
        let seen=s.masks().0;
        let repr=Proposal::new(&z[17],&seen,&old);
        let candidate=ProposalSet::new(&s,&z[17],&seen,&repr);
        let mut next=[0;1];
        if source.read(&mut next).unwrap()==0{break;}
        let y=next[0] as usize;
        let (l,b,_)=metric(&z[17],y);
        let anchor=&repr.laws[2];
        let (ol,ob,ow)=metric(anchor,y);
        old.observe((l,b),(ol,ob));
        if let Some(a)=candidate {
            let i=a.i;let j=a.j;
            let win=(j==y) as u8 as f64;
            let lost=ow as u8 as f64;
            let mut record=[0.;23];
            record[..14].copy_from_slice(&[
               s.clock.seen as f64,win,lost,z[17][i],z[17][j],anchor[i],anchor[j],a.theta,
               a.votes[0] as u8 as f64,a.votes[1] as u8 as f64,
               s.full.raw.support(s.clock.hist) as f64,a.arithmetic.count as f64,a.geometric.count as f64,
               a.geometric.scale
            ]);
            for (k,p) in [&a.ratio,&a.arithmetic.law,&a.geometric.law].iter().enumerate(){
                let (nl,nb,good)=metric(p,y);
                assert_eq!(good,j==y);
                record[14+3*k]=nl-ol;
                record[15+3*k]=nb-ob;
                record[16+3*k]=(anchor[i]/p[i]).ln();
            }
            for v in record{sink.write_all(&v.to_le_bytes()).unwrap();}
        }
        s.arrival(next[0],&z);
    }
    sink.flush().unwrap();
}
