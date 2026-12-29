use std::io::{Read,BufReader};
use std::fs::File;

pub struct Affine { pub weights:Vec<f32>, pub bias:Vec<f32> }
impl Affine {
    pub fn read(r:&mut BufReader<File>, d:usize, k:usize)->Self {
        fn words(r:&mut BufReader<File>, len:usize)->Vec<f32> {
            let mut data=vec![0u8;len*4];
            r.read_exact(&mut data).expect("complete tensor");
            let v:Vec<f32>=data.chunks_exact(4).map(|u|f32::from_le_bytes(u.try_into().expect("number"))).collect();
            assert!(v.iter().all(|x|x.is_finite()));
            v
        }
        Self{weights:words(r,d*k),bias:words(r,d)}
    }
    pub fn apply(&self,x:&[f32])->Vec<f32> {
        assert_eq!(self.weights.len(),x.len()*self.bias.len());
        self.weights.chunks_exact(x.len()).zip(&self.bias).map(|(row,b)| {
            let sum:f64=row.iter().zip(x).map(|(a,v)|f64::from(*a)*f64::from(*v)).sum();
            sum as f32 + b
        }).collect()
    }
}
struct Block {
    drive:Affine,time:Affine,gate:Affine,out:Affine,
    boundary:Vec<f32>,ready:Vec<f32>,
}
fn advance(x:f32,clock:f32,b:f32,u:f32)->(f32,f32) {
    let y=(0.825-x).max(0.);
    let z=(-y).exp();
    let g=-(-y).exp_m1();
    let call=(g*g*((469./2474.)*(2.+z)+(2944./11133.)*(3.+2.*z+z*z))
             +(640./3711.)*(y*z.powi(4)-g)).clamp(0.,1.);
    let put=((1.+3.*y)*(-3.*y).exp()).clamp(0.,1.);
    let hit=if x<=0.825 {(0.625+0.5*y)*z*z} else {1.-0.375*(2.*(0.825-x)).exp()};
    let dt=0.05+0.95/(1.+(-clock).exp());
    let rate=0.5+hit;
    let steady=0.5/rate;
    let target=(3.*call+9.*put+4.*steady*hit)/16.;
    let (db,da)=((-0.75*dt).exp(),(-rate*dt).exp());
    let v=(rate-0.75)*dt;
    let phi=if v.abs()<1.0e-4_f32 {1.+v*(-0.5+v*(1./6.-v/24.))} else {-(-v).exp_m1()/v};
    let cross=0.1875*hit*dt*db*phi;
    let rb=-(-0.75*dt).exp_m1()*target-cross*steady;
    let ra=-(-rate*dt).exp_m1()*steady;
    let result=(db*b+cross*u+rb,da*u+ra);
    assert!((0.0..=1.0).contains(&result.0) && (0.0..=1.0).contains(&result.1));
    result
}

pub struct Model {project:Affine,layers:Vec<Block>}
impl Model {
    pub fn load(r:&mut BufReader<File>,d:usize,n:usize)->Self {
        let project=Affine::read(r,d,32);
        let layers=(0..n).map(|_|Block{
            drive:Affine::read(r,d,d),time:Affine::read(r,d,d),
            gate:Affine::read(r,d,d),out:Affine::read(r,d,d),
            boundary:vec![0.5;d],ready:vec![0.5;d]
        }).collect();
        Self{project,layers}
    }

    pub fn apply(&mut self,x:&[f32])->Vec<f32> {
        let mut h=self.project.apply(x);
        let scale=(1./(self.layers.len() as f64).sqrt()) as f32;
        for l in &mut self.layers {
            let sum:f64=h.iter().map(|v|f64::from(*v)*f64::from(*v)).sum();
            let den=(sum/(h.len() as f64)+1.0e-6).sqrt() as f32;
            let norm:Vec<f32>=h.iter().map(|v|v/den).collect();
            let drive=l.drive.apply(&norm);
            let clock=l.time.apply(&norm);
            let gate=l.gate.apply(&norm);
            let mut signal=vec![0.;h.len()];
            for i in 0..h.len() {
                (l.boundary[i],l.ready[i])=advance(drive[i],clock[i],l.boundary[i],l.ready[i]);
                signal[i]=6.*(l.boundary[i]-0.375)/(1.+(-gate[i]).exp());
            }
            for (a,b) in h.iter_mut().zip(l.out.apply(&signal)) { *a+=scale*b; }
        }
        h
    }
}
