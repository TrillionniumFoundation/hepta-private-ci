
// Probability projections for one challenger under a weak top constraint.
// mode=false gives Euclidean and KL(p||q), true gives KL(q||p).
const EPS:f64=1.0/1099511627776.0;
struct Projected {
    law:Law,
    mass:f64,
    scale:f64,
    count:usize,
}
fn project(p:&Law,i:usize,j:usize,inverse:bool)->Projected {
    assert!(i!=j && i==route::top(p));
    let mut order:Vec<usize>=(0..256).filter(|&k|k!=j && p[k]>p[j]).collect();
    order.sort_unstable_by(|&u,&v|p[v].total_cmp(&p[u]).then(u.cmp(&v)));
    let mut level=p[j];
    let mut count=1usize;
    for &k in &order{
        if p[k]<=level {break;}
        let n=count as f64;
        level=if inverse{((n*level.ln()+p[k].ln())/(n+1.)).exp()}else{(n*level+p[k])/(n+1.)};
        count+=1;
    }
    let mut law:Law=std::array::from_fn(|k|if k==j{level}else{p[k].min(level)});
    let scale=if inverse{1./law.iter().sum::<f64>()}else{1.};
    if inverse{for v in &mut law{*v*=scale;}}
    let mass=law[j];
    assert!(mass>EPS && (law.iter().sum::<f64>()-1.).abs()<1.0e-10);
    // Deterministic tie resolution, identical for both laws.
    law[i]-=EPS;law[j]+=EPS;
    assert_eq!(route::top(&law),j);
    Projected{law,mass,scale,count}
}
struct ProposalSet{
    i:usize,
    j:usize,
    ratio:Law,
    arithmetic:Projected,
    geometric:Projected,
    theta:f64,
    votes:[bool;2],
}
impl ProposalSet{
    fn new(state:&State,p:&Law,seen:&[bool;256],base:&Proposal)->Option<Self>{
        let i=route::top(p);
        if !seen[i] || !seen.contains(&false){return None;}
        let u=base.u;
        let masked:Law=std::array::from_fn(|k|if seen[k]{-1.}else{p[k]});
        let j=route::top(&masked);
        let gap=p[i]-p[j];
        let theta=gap/(gap+p[j]/u);
        if theta>=0.25{return None;}
        let ratio=moved(p,seen,u,0.25);
        if route::top(&ratio)!=j{return None;}
        let votes=[2,4].map(|d|{
            let law=state.full.kn.predict(state.clock.hist,d);
            law[j]>law[i]
        });
        let anchor=&base.laws[2];
        let arithmetic=project(anchor,i,j,false);
        let geometric=project(anchor,i,j,true);
        Some(Self{i,j,ratio,arithmetic,geometric,theta,votes})
    }
}
