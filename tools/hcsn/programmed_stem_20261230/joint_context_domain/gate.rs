
// Branch tests only, outside the holdout. A historical state is held fixed.
// Exercise admissible and inadmissible ledgers without pretending they are natural traffic.
fn main(){
    let mut s=State::new();
    let mut w=Wallet::new();
    let mut input=std::io::BufReader::new(std::io::stdin().lock());
    loop {
        let row=Row::before(&s,&w);
        let orig=route::top(&row.origin[17]);
        if orig!=route::top(&row.arms[UNION]) {
            let limit=16+s.clock.seen/256;
            let mut probe=w;
            probe.cash=[Funds{nll:8.,brier:8.};N];
            probe.hits=[16;N];
            probe.lost=[limit-1;N];
            let eligible=Row::before(&s,&probe);
            let new=route::top(&eligible.arms[UNION]);
            assert_ne!(orig,new);
            probe.lost=[limit;N];
            let blocked=Row::before(&s,&probe);
            assert_eq!(orig,route::top(&blocked.arms[UNION]));
            assert_eq!(new,route::top(&blocked.arms[UNCAPPED]));
            probe.lost=[0;N];
            probe.hits=[0;N];
            let empty=Row::before(&s,&probe);
            assert_eq!(orig,route::top(&empty.arms[UNION]));
            assert_eq!(orig,route::top(&empty.arms[UNCAPPED]));
            probe.hits=[16;N];
            probe.cash=[Funds{nll:0.,brier:8.};N];
            let no_log=Row::before(&s,&probe);
            assert_eq!(orig,route::top(&no_log.arms[UNION]));
            probe.cash=[Funds{nll:8.,brier:0.};N];
            let no_brier=Row::before(&s,&probe);
            assert_eq!(orig,route::top(&no_brier.arms[UNION]));
            println!("{} {}",s.clock.seen,limit);
            break;
        }
        let mut y=[0;1];
        input.read_exact(&mut y).unwrap();
        row.settle(&mut s,&mut w,y[0]);
    }
}
