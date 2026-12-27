use hcsn_qvi::*;
use std::io::{self,Read,Write};
fn get<const N:usize>(b:&mut &[u8])->[u8;N]{
    let (a,r)=b.split_at(N);*b=r;a.try_into().unwrap()
}
fn norm(b:f64)->f64{2.0*(b-LOW)/SPAN-1.0}
fn gain(x:f64)->f64{x.max(0.)+(-x.abs()).exp().ln_1p()}
fn target(x:f64)->f64{
    let z=(-x.abs()).exp();
    LOW+SPAN*(if x>=0.{1./(1.+z)}else{z/(1.+z)})
}
fn emit(w:&mut impl Write,values:&[f64]){
    for &x in values{assert!(x.is_finite());w.write_all(&x.to_le_bytes()).unwrap();}
}

struct Fields{
    k:f64,
    scale:f64,
    wait:[f64;8],
    call:[f64;40],
    risk:[f64;40],
}
fn psi(z:f64)->f64{let h=(-z).exp();h*(2.-h)}
impl Fields{
    fn new()->Self{
        let k=((MU*MU+2.*R*SIGMA*SIGMA).sqrt()+MU)/(SIGMA*SIGMA);
        let value=|z:f64| Q/(R*k)*(z+(-z).exp_m1());
        let scale=value(k*LENGTH);
        let z=|j:usize| k*((j as f64+0.5)*SPACING);
        Self{k,scale,wait:std::array::from_fn(|j|(-R*(j as f64+0.5)*DT).exp()),
             call:std::array::from_fn(|j|value(z(j))/scale),
             risk:std::array::from_fn(|j|psi(z(j)))}
    }
    // Counterfactual observation deltas. The propagated state is never overwritten.
    fn changes(&self,s:&State,c:usize,mode:&str)->[f64;2]{
        if mode!="age"&&mode!="point"{return [0.,0.]}
        let b=s.boundary[c];
        let z=self.k*(RESET-b);
        let a=-(-R*TAU).exp_m1()/(1.-(-R*TAU).exp()*psi(z));
        if mode=="age"{
            let avg=s.age[c].iter().sum::<f64>()/(AGE as f64);
            let dw:f64=(0..8).map(|j|(avg-s.age[c][j])*self.wait[j]).sum();
            let value=Q/R*(b+SIGMA*SIGMA*self.k/(2.*R))+Q/(R*self.k)*(z+(-z).exp_m1());
            return [dw*value/self.scale,dw*a*psi(z)]
        }
        let p=&s.active[c];
        let mass=p.iter().sum::<f64>();
        assert!(mass>0.);
        let m:f64=(0..40).map(|j|p[j]*((j as f64+0.5)*SPACING)).sum();
        let u=self.k*(m/mass);
        let call=mass*(Q/(R*self.k)*(u+(-u).exp_m1()))/self.scale;
        let dc=call-(0..40).map(|j|p[j]*self.call[j]).sum::<f64>();
        let dr=a*(mass*psi(u)-(0..40).map(|j|p[j]*self.risk[j]).sum::<f64>());
        assert!(dc<=1.0e-13);
        [dc,dr]
    }
}

fn control(model:&Model,fields:&Fields,x:&[[f64;5]],mode:&str,out:&Output,w:&mut impl Write){
    assert!(matches!(mode,"same"|"mean"|"reverse"|"age"|"point"));
    let p=model.parameters();
    let mut s=model.initial_state().unwrap();
    let mut msgs=[[0.;4];80];
    for (t,row)in msgs.iter_mut().enumerate(){
        let old=if t==0{&s}else{&out.trace[t-1].state};
        *row=std::array::from_fn(|j|norm(old.boundary[j]));
    }
    let mean:[f64;4]=std::array::from_fn(|j|msgs.iter().map(|v|v[j]).sum::<f64>()/80.);
    let mut feat=[0.;8];
    let mut events=[0.;8];
    let mut err=0f64;
    let mut lowest=1f64;
    for (t,&frame)in x.iter().enumerate(){
        let step=model.step(&s,frame).unwrap();
        let mut v=step.velocity;
        let lower=match mode{"reverse"=>msgs[79-t],"mean"=>mean,_=>msgs[t]};
        for c in 4..8{
            let d=fields.changes(&s,c,mode);
            let a=step.observations[c];
            let mut f=p[20+c];
            f+= -gain(p[28+2*c])*(a[0]+d[0])+gain(p[29+2*c])*(a[1]+d[1]);
            f+=p[44+c]*norm(s.boundary[c]);
            for j in 0..4{f+=p[52+4*(c-4)+j]*lower[j]}
            v[c]=RELAXATION*(target(f)-s.boundary[c]);
            if mode=="same"{assert_eq!(v[c],out.trace[t].velocity[c])}
        }
        let (next,hit)=law_step(&s,v).unwrap();
        for c in 0..8{
            if c<4||mode=="same"{
                let r=&out.trace[t];
                assert_eq!(next.boundary[c],r.state.boundary[c]);
                assert_eq!(next.active[c],r.state.active[c]);
                assert_eq!(next.age[c],r.state.age[c]);
                assert_eq!(next.escape[c],r.state.escape[c]);
            }
            events[c]+=hit[c];
            err=err.max((next.mass(c)-1.).abs());
            for &q in next.active[c].iter().chain(next.age[c].iter()){lowest=lowest.min(q)}
        }
        s=next;
        for j in 0..4{feat[j]+=norm(s.boundary[4+j]);}
    }
    for j in 0..4{feat[j]/=80.;feat[4+j]=norm(s.boundary[4+j]);}
    let z:[f64;10]=std::array::from_fn(|c|{
        let mut y=p[156+c];
        for j in 0..8{y+=feat[j]*p[76+j*10+c];}
        y
    });
    if mode=="same"{
        assert_eq!(feat,out.features);assert_eq!(z,out.logits);assert_eq!(events,out.event_count);
    }
    emit(w,&feat);emit(w,&z);emit(w,&events);emit(w,&[err,lowest]);
}
fn main(){
    let mode=std::env::args().nth(1).unwrap();
    let mut data=Vec::new();
    io::stdin().read_to_end(&mut data).unwrap();
    let mut b=&data[..];
    let raw=get::<1526>(&mut b);
    let m=Model::decode(&raw).unwrap();
    assert_eq!(m.encode(),raw);
    let f=Fields::new();
    let n=u32::from_le_bytes(get(&mut b))as usize;
    assert!(n<=5999&&b.len()==160*n);
    let mut w=io::BufWriter::new(io::stdout().lock());
    for _ in 0..n{
        let seq:[[f64;5];8]=std::array::from_fn(|_|std::array::from_fn(|_|f32::from_le_bytes(get(&mut b))as f64));
        let x:[[f64;5];80]=std::array::from_fn(|t|seq[t/10]);
        if mode=="base"{
            let y=m.forward(&x,TraceMode::Omit).unwrap();
            emit(&mut w,&y.features);emit(&mut w,&y.logits);emit(&mut w,&y.event_count);
            emit(&mut w,&[y.maximum_mass_error,y.minimum_probability]);
        }else{
            let y=m.forward(&x,TraceMode::Retain).unwrap();
            control(&m,&f,&x,&mode,&y,&mut w);
        }
    }
    assert!(b.is_empty());assert_eq!(m.encode(),raw);
}
