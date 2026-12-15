//! Conditional log-odds operator. Calibration data and test data have separate entry points.
pub type Score=[f64;10];
pub fn winner(v:&Score)->usize {
    (1..10).fold(0,|k,j| if v[j]>v[k]{j}else{k})
}
pub fn mass(u:f64,v:f64)->f64 {u.max(v)+(-(u-v).abs()).exp().ln_1p()}
fn unit(x:f64)->f64 {
    if x<=0. {return 0.;}
    if x>=1. {return 1.;}
    let tail=|t:f64|{
        let q=-(-0.15*t).exp_m1();
        q*q*(6.-4.*q+q*q)
    };
    tail(x)/(tail(x)+tail(1.-x))
}
fn gate(v:&Score,i:usize,j:usize,mode:usize)->f64{
    let hit=|x:f64| (0..10).filter(|&k|k!=i && k!=j)
        .map(|k|unit((x-v[k])/0.05)).product::<f64>();
    match mode{
        0=>hit(mass(v[i],v[j])-std::f64::consts::LN_2),
        1=>1.-(1.-hit(v[i]))*(1.-hit(v[j])),
        2=>1.,
        _=>panic!("unknown gate")
    }
}
fn scalar(d:impl Fn(f64)->f64)->f64{
    if d(0.)>=0. {return 0.;}
    if d(1.)<=0. {return 1.;}
    let (mut a,mut b)=(0.,1.);
    for _ in 0..52 {
        let c=0.5*(a+b);
        if d(c)>0. {b=c;} else {a=c;}
    }
    0.5*(a+b)
}
pub fn blend(base:&[Score],target:&[Score],y:&[u8])->f64{
    assert_eq!(base.len(),target.len()); assert_eq!(base.len(),y.len());
    scalar(|a|base.iter().zip(target).zip(y).map(|((v,t),&label)|{
        let z:Score=std::array::from_fn(|k|v[k]+a*(t[k]-v[k]));
        let high=z[winner(&z)];
        let e=z.map(|s|(s-high).exp());
        let b=label as usize;
        (0..10).map(|k|e[k]*(t[k]-v[k])).sum::<f64>()/e.iter().sum::<f64>()-(t[b]-v[b])
    }).sum::<f64>())
}
pub fn loss(v:&[Score],y:&[u8])->f64{
    v.iter().zip(y).map(|(s,&c)|{
        let m=s[winner(s)];
        m-s[c as usize]+s.iter().map(|&q|(q-m).exp()).sum::<f64>().ln()
    }).sum()
}
pub fn fit(base:&[Score],target:&[Score],y:&[u8],i:usize,j:usize,mode:usize)->f64{
    assert_eq!(base.len(),target.len()); assert_eq!(base.len(),y.len());
    let rows:Vec<(f64,f64,f64)>=base.iter().zip(target).zip(y)
        .filter_map(|((v,u),&c)|{
            let k=c as usize;
            if k!=i && k!=j {return None;}
            let r=v[i]-v[j];
            Some((r,gate(v,i,j,mode)*(u[i]-u[j]-r),if k==i{1.}else{0.}))
        }).collect();
    scalar(|a|rows.iter().map(|&(r,d,q)|d*(1./(1.+(-r-a*d).exp())-q)).sum())
}
pub fn apply(v:&mut Score,target:&Score,i:usize,j:usize,mode:usize,t:f64){
    let a=t*gate(v,i,j,mode);
    if a==0. {return;}
    let u=v[i]-v[j];
    let updated=u+a*(target[i]-target[j]-u);
    let m=mass(v[i],v[j]);
    v[i]=m-mass(0.,-updated);
    v[j]=m-mass(0.,updated);
}
