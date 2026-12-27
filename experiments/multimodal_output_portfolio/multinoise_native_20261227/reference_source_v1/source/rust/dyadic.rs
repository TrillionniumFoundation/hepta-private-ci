//! Exact bounded comparison 16*m*nu^2*h <= 27 from binary64 words.
//! Three u64 limbs suffice: at most 3*53+7=166 numerator bits.
//! No general big-integer API, division, root or transcendental approximation.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
struct U192([u64;3]);
impl U192{
    fn mul(&mut self,x:u64)->Result<(),&'static str>{
        let mut carry=0u128;
        for v in &mut self.0{let t=(*v as u128)*(x as u128)+carry;*v=t as u64;carry=t>>64;}
        if carry!=0{Err("CFLIntegerRange")}else{Ok(())}
    }
    fn bits(&self)->u32{
        for i in (0..3).rev(){if self.0[i]!=0{return 64*i as u32+64-self.0[i].leading_zeros();}}0
    }
    fn le(&self,other:&Self)->bool{
        for i in (0..3).rev(){if self.0[i]!=other.0[i]{return self.0[i]<other.0[i];}}true
    }
}
fn parts(x:f64)->Result<(u64,i32),&'static str>{
    if !x.is_finite()||x<0.0||x>1.0{return Err("CFLWordDomain");}
    let u=x.to_bits();let exponent=((u>>52)&0x7ff) as i32;let fraction=u&((1u64<<52)-1);
    Ok(if exponent==0{(fraction,-1074)}else{((1u64<<52)|fraction,exponent-1023-52)})
}
pub fn admissible(nu:f64,h:f64,m:usize)->Result<bool,&'static str>{
    if !(1..=8).contains(&m)||!(1.0/65536.0..=1.0).contains(&h){return Err("CFLShapeClock");}
    let (n,en)=parts(nu)?;let (t,et)=parts(h)?;
    let mut left=U192([1,0,0]);for factor in [n,n,t,16*m as u64]{left.mul(factor)?;}
    let shift=-(2*en+et);if shift<0{return Err("CFLExponent");}
    // Compare numerator with 27*2^shift by bit-length first, including zeros.
    let right_bits=shift as u32+5;
    if left.bits()!=right_bits{return Ok(left.bits()<right_bits);}
    if right_bits>192{return Ok(true);}
    let mut right=U192([0,0,0]);
    for bit in 0..5{if (27u64>>bit)&1==1{let pos=shift as usize+bit;right.0[pos/64]|=1u64<<(pos%64);}}
    Ok(left.le(&right))
}
