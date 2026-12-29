//! Real implicit C0 formulas evaluated in ordinary binary64.
//! Not AD of floating-point execution and not a hard-codec gradient.
use crate::dyadic;
use crate::json::{obj,s,V};

pub const ROOT_STEPS:usize=64;
pub const ROOT_RESIDUAL_LIMIT:f64=1e-12;
pub const SEMANTICS:&str="REAL_IMPLICIT_FORMULA_AT_RETAINED_F64_ROOT_NOT_IEEE_OR_HARD_CODEC_AD";
pub fn word(x:f64)->V{s(format!("{:016x}",x.to_bits()))}
pub fn words(x:&[f64])->V{V::A(x.iter().copied().map(word).collect())}
pub fn pairs(x:&[[f64;2]])->V{V::A(x.iter().map(|r|words(r)).collect())}

#[derive(Clone,Copy,Debug,PartialEq,Eq)]
pub enum Risk{Component,Radial}
impl Risk{
    pub fn name(self)->&'static str{match self{Self::Component=>"component",Self::Radial=>"radial"}}
    pub fn parse(s:&str)->Result<Self,&'static str>{match s{"component"=>Ok(Self::Component),"radial"=>Ok(Self::Radial),_=>Err("RiskEnum")}}
}
#[derive(Clone,Debug)]
pub struct Input{
    pub m:usize,pub kind:Risk,pub h:f64,
    /// ell, beta, kappa, nu. Every slot is independent; h is fixed.
    pub coefficients:[f64;4],
    /// [plus,minus] for noise coordinate j, never old scalar [minus,plus].
    pub children:Vec<[f64;2]>,
}
impl Input{
    pub fn admit(&self)->Result<(),&'static str>{
        if !(1..=8).contains(&self.m)||self.children.len()!=self.m{return Err("ChildrenShape");}
        if !self.h.is_finite()||!(1.0/65536.0..=1.0).contains(&self.h){return Err("FixedHDomain");}
        if self.coefficients.iter().any(|x|!x.is_finite())
            ||self.children.iter().flatten().any(|x|!x.is_finite()) {return Err("NonFiniteInput");}
        if self.coefficients[0].abs()>8.0
            ||self.coefficients[1..].iter().any(|x|!(0.0..=1.0).contains(x))
            ||self.children.iter().flatten().any(|x|x.abs()>8.0){return Err("ParameterBox");}
        if !dyadic::admissible(self.coefficients[3],self.h,self.m)?{return Err("ExactInputCFLRejected");}
        Ok(())
    }
}
#[derive(Clone,Debug)]
pub struct Primal{
    pub input:Input,pub mean:f64,pub scale:f64,pub z:Vec<f64>,pub norm:f64,
    pub risk:f64,pub gradient:Vec<f64>,pub rhs:f64,pub lower:f64,pub upper:f64,
    pub root:f64,pub residual:f64,pub denominator:f64,
    pub numerators:Vec<[f64;2]>,pub unit_children:Vec<[f64;2]>,pub unit_coefficients:[f64;4],
}
fn tanh_and_sech2(x:f64)->(f64,f64){
    let t=x.tanh();let e=(-2.0*x.abs()).exp();let d=1.0+e;
    (t,(4.0*e)/(d*d))
}
fn risk(z:&[f64],kind:Risk)->(f64,Vec<f64>,f64){
    // hypot preserves very small nonzero radii that a sum of squares can erase.
    let norm=z.iter().fold(0.0_f64,|r,x|r.hypot(*x));
    match kind{
        Risk::Component=>{
            let mut value=0.0;let mut gradient=Vec::with_capacity(z.len());
            for x in z{let (t,q)=tanh_and_sech2(*x);value+=t*t;gradient.push((2.0*t)*q);}
            (value,gradient,norm)
        }
        Risk::Radial=>{
            if norm==0.0{return (0.0,vec![0.0;z.len()],norm);}
            let (t,q)=tanh_and_sech2(norm);let factor=(2.0*t)*q;
            (t*t,z.iter().map(|x|factor*(*x/norm)).collect(),norm)
        }
    }
}
fn cubic(y:f64,h:f64,beta:f64,kappa:f64)->f64{
    (1.0+beta*h)*y+(kappa*h)*((y*y)*y)
}
pub fn forward(input:&Input)->Result<Primal,&'static str>{
    input.admit()?;
    let [ell,beta,kappa,nu]=input.coefficients;
    let m=input.m as f64;let h=input.h;let scale=(m*h).sqrt();
    let mut total=0.0;for pair in &input.children{total+=pair[0];total+=pair[1];}
    let mean=total/(2.0*m);
    let z:Vec<f64>=input.children.iter().map(|p|(p[0]-p[1])/(2.0*scale)).collect();
    let (rv,gradient,norm)=risk(&z,input.kind);
    let rhs=mean+h*ell-(nu*h)*rv;
    let bound=rhs.abs()/(1.0+beta*h);let (mut lower,mut upper)=(-bound,bound);
    for _ in 0..ROOT_STEPS{
        let mid=0.5*lower+0.5*upper;
        if cubic(mid,h,beta,kappa)<rhs{lower=mid;}else{upper=mid;}
    }
    let root=0.5*lower+0.5*upper;
    let residual=cubic(root,h,beta,kappa)-rhs;
    let denominator=1.0+beta*h+((3.0*kappa)*h)*(root*root);
    let uniform=1.0/(2.0*m);
    let numerators:Vec<[f64;2]>=gradient.iter().map(|g|{
        let shift=((nu*h)*g)/(2.0*scale);[uniform-shift,uniform+shift]
    }).collect();
    let unit_children=numerators.iter().map(|p|[p[0]/denominator,p[1]/denominator]).collect();
    let a=1.0/denominator;
    let unit_coefficients=[a*h,-(a*h)*root,-(a*h)*((root*root)*root),-(a*h)*rv];
    Ok(Primal{input:input.clone(),mean,scale,z,norm,risk:rv,gradient,rhs,lower,upper,root,
        residual,denominator,numerators,unit_children,unit_coefficients})
}
impl Primal{
    pub fn checks(&self)->Vec<&'static str>{
        let mut errors=Vec::new();
        let values=[self.mean,self.scale,self.norm,self.risk,self.rhs,self.lower,self.upper,
            self.root,self.residual,self.denominator,self.upper-self.lower];
        if values.iter().chain(&self.z).chain(&self.gradient).chain(self.numerators.iter().flatten())
            .chain(self.unit_children.iter().flatten()).chain(&self.unit_coefficients).any(|x|!x.is_finite()){
            errors.push("NonFiniteNumericalReturn");
        }
        if self.denominator<=0.0||self.lower>self.upper||self.root<self.lower||self.root>self.upper{
            errors.push("RootDomain");
        }
        if self.residual.abs()>ROOT_RESIDUAL_LIMIT{errors.push("RootResidual");}
        // Zero partials at the CFL boundary are allowed. Never clip a negative.
        if self.unit_children.iter().flatten().any(|x|*x<0.0){errors.push("F64ChildNegative");}
        let sum:f64=self.unit_children.iter().flatten().sum();let expected=1.0/self.denominator;
        if (sum-expected).abs()>64.0*f64::EPSILON*(1.0+expected.abs()){
            errors.push("F64ChildSumResidual");
        }
        errors
    }
    pub fn fields(&self)->Vec<(&'static str,V)>{
        let unit_sum:f64=self.unit_children.iter().flatten().sum();
        vec![("m",V::U(self.input.m as u64)),("risk_kind",s(self.input.kind.name())),
            ("h_word",word(self.input.h)),("coefficient_words",words(&self.input.coefficients)),
            ("children_words",pairs(&self.input.children)),("root_word",word(self.root)),
            ("mean_word",word(self.mean)),("stencil_scale_word",word(self.scale)),("norm_word",word(self.norm)),
            ("rhs_word",word(self.rhs)),("z_words",words(&self.z)),("risk_word",word(self.risk)),
            ("risk_gradient_words",words(&self.gradient)),("denominator_word",word(self.denominator)),
            ("child_numerator_words",pairs(&self.numerators)),("unit_children_partials_words",pairs(&self.unit_children)),
            ("unit_coefficient_partials_words",words(&self.unit_coefficients)),
            ("unit_children_sum_word",word(unit_sum)),("unit_children_sum_residual_word",word(unit_sum-1.0/self.denominator)),
            ("real_theorem_contraction_bound_evaluated_F64_word",word(1.0/(1.0+self.input.coefficients[1]*self.input.h))),
            ("root_diagnostics",obj(vec![("algorithm_id",s("std-f64-fixed64-bisection.v1")),
                ("iterations",V::U(ROOT_STEPS as u64)),("lower_word",word(self.lower)),("upper_word",word(self.upper)),
                ("width_word",word(self.upper-self.lower)),("residual_word",word(self.residual)),
                ("residual_semantics",s("ORDINARY_F64_NOT_DIRECTED_REAL_ENCLOSURE")),
                ("bracket_semantics",s("ORDINARY_F64_NOT_DIRECTED_REAL_ENCLOSURE")),
                ("cfl_exact_input_check",s("THREE_U64_LIMBS_16_M_NU2_H_LE_27"))])),
            ("derivative_semantics",s(SEMANTICS))]
    }
}
#[derive(Clone,Debug)]
pub struct Pullback{pub seed:f64,pub children:Vec<[f64;2]>,pub coefficients:[f64;4],pub sum_residual:f64}
pub fn vjp(p:&Primal,seed:f64)->Result<Pullback,&'static str>{
    if !seed.is_finite()||seed.abs()>65536.0{return Err("SeedDomain");}
    if !p.checks().is_empty(){return Err("PrimalNotAdmitted");}
    let a=seed/p.denominator;let h=p.input.h;let y=p.root;
    let children:Vec<[f64;2]>=p.numerators.iter().map(|n|[a*n[0],a*n[1]]).collect();
    let coefficients=[a*h,-(a*h)*y,-(a*h)*((y*y)*y),-(a*h)*p.risk];
    let sum:f64=children.iter().flatten().sum();
    Ok(Pullback{seed,children,coefficients,sum_residual:sum-a})
}
impl Pullback{
    pub fn checks(&self,p:&Primal)->Vec<&'static str>{
        let mut errors=Vec::new();
        if self.children.iter().flatten().chain(&self.coefficients).any(|x|!x.is_finite())
            ||!self.sum_residual.is_finite(){errors.push("NonFiniteVJPReturn");}
        if self.children.iter().flatten().any(|x|
            (self.seed>0.0&&*x<0.0)||(self.seed<0.0&&*x>0.0)||(self.seed==0.0&&*x!=0.0)){
            errors.push("F64SeedChildSign");
        }
        if self.sum_residual.abs()>64.0*f64::EPSILON*(1.0+(self.seed/p.denominator).abs()){
            errors.push("F64VJPSumResidual");
        }
        errors
    }
    pub fn fields(&self)->Vec<(&'static str,V)>{
        vec![("seed_word",word(self.seed)),("children_bar_words",pairs(&self.children)),
            ("coefficient_bar_words",words(&self.coefficients)),("sum_residual_word",word(self.sum_residual)),
            ("h_cotangent_scope",s("FIXED_NOT_REQUESTED")),("derivative_semantics",s(SEMANTICS))]
    }
}
#[derive(Clone,Debug)]
pub struct Selection{pub root:f64,pub roots:Vec<f64>,pub winner:usize,pub active:Vec<bool>}
pub fn select_values(roots:&[f64])->Result<Selection,&'static str>{
    if roots.is_empty()||roots.len()>8||roots.iter().any(|x|!x.is_finite()){return Err("MaxShapeFinite");}
    let mut winner=0;for i in 1..roots.len(){if roots[i]>roots[winner]{winner=i;}}
    let root=roots[winner];let active=roots.iter().map(|x|*x==root).collect();
    Ok(Selection{root,roots:roots.to_vec(),winner,active})
}
pub fn select(primals:&[&Primal])->Result<Selection,&'static str>{
    if primals.is_empty()||primals.len()>8{return Err("MaxShape");}
    let first=primals[0];
    for p in primals{
        if p.input.m!=first.input.m||p.input.kind!=first.input.kind||p.input.h.to_bits()!=first.input.h.to_bits()
            ||!p.checks().is_empty(){return Err("MaxCompatiblePrimal");}
    }
    select_values(&primals.iter().map(|p|p.root).collect::<Vec<_>>())
}
impl Selection{
    pub fn fields(&self)->Vec<(&'static str,V)>{
        vec![("root_word",word(self.root)),("root_words",words(&self.roots)),
            ("chosen_index",V::U(self.winner as u64)),("active_mask",V::A(self.active.iter().map(|x|V::Bool(*x)).collect())),
            ("tie_rule",s("FIRST_MAX_LOWEST_INDEX")),("selection_semantics",s("F64_SELECTED_BRANCH_CLARKE_CHOICE_NOT_ALL_DIRECTIONAL_DERIVATIVES"))]
    }
}
