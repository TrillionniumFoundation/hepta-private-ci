//! Fixed synthetic-data qualification source. Compiling it does not run it.
//! A later separately authorized job must retain stdout/stderr before judging.
use std::io::{Cursor,Write};
use crate::{c0::{self,Input,Primal,Risk},dyadic,json::{self,obj,s,V},protocol,sha256};

const SOURCE:&str="1111111111111111111111111111111111111111111111111111111111111111";
const PROFILE:&str="2222222222222222222222222222222222222222222222222222222222222222";
const CONDITION:&str="3333333333333333333333333333333333333333333333333333333333333333";
const FD_ATOL:f64=1.0/134217728.0; // 2^-27: this new synthetic matrix only.
const FD_RTOL:f64=1.0/1048576.0;   // 2^-20: does not change any old experiment.
fn emit(case:&str,label:&str,value:V){
    let line=obj(vec![("schema",s("ndu.multinoise.synthetic-original.v1")),("case",s(case)),
        ("label",s(label)),("value",value)]).encode();
    let mut out=std::io::stdout().lock();writeln!(out,"{line}").unwrap();out.flush().unwrap();
}
fn close(case:&str,a:f64,b:f64,tol:f64){
    emit(case,"comparison",obj(vec![("actual_word",c0::word(a)),("reference_word",c0::word(b)),
        ("absolute_error_word",c0::word((a-b).abs())),("tolerance_word",c0::word(tol))]));
    assert!(a.is_finite()&&b.is_finite()&&(a-b).abs()<=tol);
}
fn p(case:&str,input:Input)->Primal{
    emit(case,"forward_request",obj(vec![("m",V::U(input.m as u64)),("risk_kind",s(input.kind.name())),
        ("h_word",c0::word(input.h)),("coefficient_words",c0::words(&input.coefficients)),
        ("children_words",c0::pairs(&input.children))]));
    let returned=c0::forward(&input);
    match returned{Ok(value)=>{emit(case,"forward_return",obj(value.fields()));
        let checks=value.checks();emit(case,"forward_admission",V::A(checks.iter().map(|e|s(*e)).collect()));
        assert!(checks.is_empty());value},Err(e)=>{emit(case,"forward_error",s(e));panic!("{case}: {e}")}}
}
fn pb(case:&str,primal:&Primal,seed:f64)->c0::Pullback{
    emit(case,"vjp_request",obj(vec![("seed_word",c0::word(seed))]));
    let returned=c0::vjp(primal,seed);
    match returned{Ok(value)=>{emit(case,"vjp_return",obj(value.fields()));
        let checks=value.checks(primal);emit(case,"vjp_admission",V::A(checks.iter().map(|e|s(*e)).collect()));
        assert!(checks.is_empty());value},Err(e)=>{emit(case,"vjp_error",s(e));panic!("{case}: {e}")}}
}
fn linear()->Input{Input{m:2,kind:Risk::Component,h:0.25,
    coefficients:[0.5,0.5,0.0,0.0],children:vec![[1.0,1.0];2]}}
fn nonlinear(kind:Risk)->Input{Input{m:2,kind,h:0.125,
    coefficients:[0.03,0.2,0.1,0.4],children:vec![[0.3,1.2],[1.8,0.9]]}}
fn signed(v:f64)->String{format!("{:016x}",v.to_bits())}

#[test] fn q01_standard_digest_identity(){
    for (raw,want) in [(b"".as_slice(),"e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"),
        (b"abc".as_slice(),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")]{
        let got=sha256::hex(raw);emit("Q01","digest_return",obj(vec![("input_ascii",s(std::str::from_utf8(raw).unwrap())),
            ("actual",s(&got)),("reference",s(want))]));assert_eq!(got,want);
    }
}
#[test] fn q02_canonical_json_and_bounds(){
    let value=obj(vec![("zero",c0::word(-0.0)),("arr",V::A(vec![V::U(0),V::Bool(true),V::Null]))]);
    let encoded=value.encode();let parsed=json::parse(encoded.as_bytes());
    emit("Q02","canonical_return",obj(vec![("raw",s(encoded)),("accepted",V::Bool(parsed.is_ok()))]));assert_eq!(parsed.unwrap(),value);
    let deep=format!("{}0{}","[".repeat(17),"]".repeat(17));
    let huge=format!("[{}]",vec!["0";513].join(","));
    for raw in ["{\"a\":0,\"a\":1}".to_owned(),"{\"b\":0,\"a\":1}".to_owned(),"{ \"a\":0}".to_owned(),
        "01".to_owned(),"1.0".to_owned(),"-1".to_owned(),deep,huge]{
        let r=json::parse(raw.as_bytes());emit("Q02","rejection_return",obj(vec![("raw",s(raw)),("error",s(r.as_ref().err().copied().unwrap_or("UNEXPECTED_SUCCESS")))]));assert!(r.is_err());
    }
}
#[test] fn q03_linear_closed_form_all_partials(){
    let primal=p("Q03",linear());let out=pb("Q03",&primal,1.0);
    close("Q03",primal.root,1.0,8.0*f64::EPSILON);
    for x in out.children.iter().flatten(){close("Q03",*x,2.0/9.0,8.0*f64::EPSILON);}
    for (a,b) in out.coefficients.iter().zip([2.0/9.0,-2.0/9.0,-2.0/9.0,0.0]){close("Q03",*a,b,8.0*f64::EPSILON);}
}
#[test] fn q04_radial_zero_and_signed_zero(){
    for kind in [Risk::Component,Risk::Radial]{
        let primal=p("Q04",Input{m:2,kind,h:0.25,coefficients:[0.0,0.2,0.1,0.5],children:vec![[0.0,-0.0],[-0.0,0.0]]});
        assert_eq!(primal.input.children[0][1].to_bits(),(-0.0_f64).to_bits());
        assert_eq!(primal.norm,0.0);assert_eq!(primal.risk,0.0);assert!(primal.gradient.iter().all(|x|*x==0.0));
        let out=pb("Q04",&primal,-0.0);assert!(out.children.iter().flatten().chain(&out.coefficients).all(|x|*x==0.0));
    }
    let tiny=f64::from_bits(((1023u64-600)<<52) as u64);
    let primal=p("Q04",Input{m:2,kind:Risk::Radial,h:0.25,coefficients:[0.0,0.2,0.1,0.5],
        children:vec![[tiny,-tiny],[0.0,0.0]]});
    assert!(primal.norm>0.0);assert!(primal.gradient[0]>0.0);
    let _=pb("Q04",&primal,1.0);
}
#[test] fn q05_one_noise_component_radial_agree(){
    let a=p("Q05",Input{m:1,kind:Risk::Component,h:0.25,coefficients:[0.03,0.2,0.1,0.4],children:vec![[0.3,1.2]]});
    let mut input=a.input.clone();input.kind=Risk::Radial;let b=p("Q05",input);
    let ap=pb("Q05",&a,1.25);let bp=pb("Q05",&b,1.25);
    close("Q05",a.root,b.root,64.0*f64::EPSILON);
    for (x,y) in ap.children.iter().flatten().chain(&ap.coefficients).zip(bp.children.iter().flatten().chain(&bp.coefficients)){
        close("Q05",*x,*y,64.0*f64::EPSILON);
    }
}
#[test] fn q06_distinct_multinoise_risks(){
    let a=p("Q06",Input{m:2,kind:Risk::Component,h:0.5,coefficients:[0.0,0.2,0.1,0.5],children:vec![[0.6,-0.6],[0.8,-0.8]]});
    let mut input=a.input.clone();input.kind=Risk::Radial;let b=p("Q06",input);
    close("Q06",b.norm,1.0,16.0*f64::EPSILON);
    emit("Q06","different_risk_roots",c0::words(&[a.risk,b.risk,a.root,b.root]));assert!(a.risk>b.risk);assert!(a.root<b.root);
}
fn coordinate_fd(case:&str,kind:Risk){
    let base=nonlinear(kind);let primal=p(case,base.clone());let out=pb(case,&primal,1.0);
    for coordinate in 0..8{
        let analytic=if coordinate<4{out.children[coordinate/2][coordinate%2]}else{out.coefficients[coordinate-4]};
        for h in [1.0/262144.0,1.0/524288.0]{
            let mut plus=base.clone();let mut minus=base.clone();
            if coordinate<4{plus.children[coordinate/2][coordinate%2]+=h;minus.children[coordinate/2][coordinate%2]-=h;}
            else{plus.coefficients[coordinate-4]+=h;minus.coefficients[coordinate-4]-=h;}
            let pp=p(case,plus);let pm=p(case,minus);let fd=(pp.root-pm.root)/(2.0*h);
            let bound=FD_ATOL+FD_RTOL*analytic.abs().max(fd.abs());
            emit(case,"coordinate_fd",obj(vec![("coordinate",V::U(coordinate as u64)),("step_word",c0::word(h)),
                ("analytic_word",c0::word(analytic)),("fd_word",c0::word(fd)),("bound_word",c0::word(bound)),
                ("signal_word",c0::word(analytic.abs())),("h_is_fixed",V::Bool(true))]));
            assert!(analytic.abs()>100.0*bound);assert!((analytic-fd).abs()<=bound);
        }
    }
    let direction=[0.25,-0.125,0.0625,-0.5,0.75,-0.25,0.125,-0.0625];
    let mut mean_bar=0.0;let mut risk_bar=0.0;
    for j in 0..2{mean_bar+=direction[2*j]+direction[2*j+1];
        risk_bar+=primal.gradient[j]*(direction[2*j]-direction[2*j+1])/(2.0*primal.scale);}
    let h=primal.input.h;let y=primal.root;
    let jvp=(mean_bar/4.0+h*direction[4]-h*y*direction[5]-h*((y*y)*y)*direction[6]
        -h*primal.risk*direction[7]-(primal.input.coefficients[3]*h)*risk_bar)/primal.denominator;
    let dot=out.children.iter().flatten().chain(&out.coefficients).zip(direction).map(|(a,b)|a*b).sum::<f64>();
    emit(case,"implicit_JVP_dot_VJP",obj(vec![("direction_words",c0::words(&direction)),
        ("jvp_word",c0::word(jvp)),("dot_word",c0::word(dot))]));
    close(case,dot,jvp,128.0*f64::EPSILON*(1.0+jvp.abs()));
}
#[test] fn q07_component_full_coordinate_vjp(){coordinate_fd("Q07",Risk::Component);}
#[test] fn q08_radial_full_coordinate_vjp(){coordinate_fd("Q08",Risk::Radial);}
#[test] fn q09_exact_binary_cfl_boundary(){
    let x=0.75_f64;
    let vectors=[(f64::from_bits(x.to_bits()-1),1.0,3,true),(x,1.0,3,true),
        (f64::from_bits(x.to_bits()+1),1.0,3,false),(1.0,1.0,1,true),(1.0,1.0,2,false),
        (f64::from_bits(1),1.0,8,true),(-0.0,1.0,8,true),(1.0,1.0/65536.0,8,true)];
    for (nu,h,m,want) in vectors{let got=dyadic::admissible(nu,h,m);
        emit("Q09","exact_cfl_return",obj(vec![("nu_word",c0::word(nu)),("h_word",c0::word(h)),("m",V::U(m as u64)),
            ("actual",V::Bool(got.as_ref().copied().unwrap_or(false))),("reference",V::Bool(want))]));assert_eq!(got.unwrap(),want);}
    // The exact equality is 16*3*(3/4)^2*1=27. This is an input-law gate,
    // not a proof that an approximate transcendental attains zero derivative.
    let out=p("Q09",Input{m:3,kind:Risk::Radial,h:1.0,coefficients:[0.0,0.0,0.0,x],children:vec![[0.0,0.0];3]});
    assert!(out.unit_children.iter().flatten().all(|x|*x>=0.0));
}
#[test] fn q10_domains_reject_before_numerics(){
    let mut inputs=Vec::new();
    let mut x=linear();x.m=0;inputs.push(x);
    let mut x=linear();x.h=0.0;inputs.push(x);
    let mut x=linear();x.children[0][0]=f64::NAN;inputs.push(x);
    let mut x=linear();x.coefficients[1]=-0.1;inputs.push(x);
    let mut x=linear();x.coefficients[2]=f64::INFINITY;inputs.push(x);
    let mut x=linear();x.h=1.0;x.coefficients[3]=1.0;inputs.push(x);
    for (i,input) in inputs.into_iter().enumerate(){let r=input.admit();
        emit("Q10","input_admission_return",obj(vec![("index",V::U(i as u64)),("error",s(r.err().unwrap_or("UNEXPECTED_SUCCESS")))]));assert!(r.is_err());}
    for word in ["7ff0000000000000","fff0000000000000","7ff8000000000001","3FF0000000000000"]{
        let r=protocol::f64_word(&s(word));emit("Q10","word_admission_return",obj(vec![("word",s(word)),("rejected",V::Bool(r.is_err()))]));assert!(r.is_err());}
}
#[test] fn q11_seed_sign_zero_and_rejection(){
    let primal=p("Q11",nonlinear(Risk::Radial));
    for seed in [-65536.0,-1.0,-0.0,0.0,1.0,65536.0]{let _=pb("Q11",&primal,seed);}
    for seed in [65537.0,f64::NAN,f64::INFINITY]{let r=c0::vjp(&primal,seed);
        emit("Q11","invalid_seed_return",obj(vec![("seed_word",c0::word(seed)),("error",s(r.as_ref().err().copied().unwrap_or("UNEXPECTED_SUCCESS")))]));assert!(r.is_err());}
}
#[test] fn q12_unique_action_max(){
    let a=p("Q12",linear());let mut input=linear();input.coefficients[0]=0.6;let b=p("Q12",input);
    let out=c0::select(&[&a,&b]).unwrap();emit("Q12","max_return",obj(out.fields()));assert_eq!(out.winner,1);assert_eq!(out.active,vec![false,true]);
    let near=c0::select_values(&[1.0,f64::from_bits(1.0_f64.to_bits()+1)]).unwrap();
    emit("Q12","one_ulp_max_return",obj(near.fields()));assert_eq!(near.winner,1);assert_eq!(near.active,vec![false,true]);
}
#[test] fn q13_tie_branch_not_universal_direction(){
    let a=p("Q13",Input{m:1,kind:Risk::Radial,h:0.5,coefficients:[0.0,0.0,0.0,0.0],children:vec![[1.0,1.0]]});
    let b=p("Q13",Input{m:1,kind:Risk::Radial,h:0.5,coefficients:[1.0,1.0,0.0,0.0],children:vec![[1.0,1.0]]});
    let out=c0::select(&[&a,&b]).unwrap();emit("Q13","tie_return",obj(out.fields()));
    assert_eq!(out.winner,0);assert_eq!(out.active,vec![true,true]);
    assert_ne!(a.unit_coefficients[0].to_bits(),b.unit_coefficients[0].to_bits());
    let zero=c0::select_values(&[-0.0,0.0]).unwrap();emit("Q13","zero_tie_return",obj(zero.fields()));
    assert_eq!(zero.winner,0);assert_eq!(zero.root.to_bits(),(-0.0_f64).to_bits());
}
fn request(operation:&str,sequence:u64,extra:Vec<(&str,V)>)->V{
    let mut fields=vec![("schema",s(protocol::REQUEST_SCHEMA)),("operation",s(operation)),("sequence",V::U(sequence))];
    if operation!="QUIT"{fields.extend(vec![("source_manifest_sha256",s(SOURCE)),("profile_sha256",s(PROFILE))]);}
    fields.extend(extra);obj(fields)
}
fn step(sequence:u64,input:&Input)->V{request("C0_STEP",sequence,vec![("conditioning_sha256",s(CONDITION)),
    ("m",V::U(input.m as u64)),("risk_kind",s(input.kind.name())),("h_word",c0::word(input.h)),
    ("coefficient_words",c0::words(&input.coefficients)),("children_words",c0::pairs(&input.children))])}
fn send(case:&str,session:&mut protocol::Session,v:V)->V{
    let raw=v.encode();emit(case,"protocol_request",s(&raw));let r=session.handle(raw.as_bytes());
    match r{Ok(out)=>{emit(case,"protocol_return",out.value.clone());assert!(!out.numerical_rejection);out.value},
        Err(e)=>{emit(case,"protocol_error",s(e));panic!("{case}: {e}")}}
}
fn fresh(case:&str)->protocol::Session{let mut x=protocol::Session::new(SOURCE,PROFILE).unwrap();send(case,&mut x,request("HELLO",1,vec![]));x}
#[test] fn q14_complete_in_memory_protocol(){
    let primal=step(2,&linear());let sha=sha256::hex(primal.encode().as_bytes());
    let commands=vec![request("HELLO",1,vec![]),primal,
        request("C0_VJP",3,vec![("session_handle",V::U(2)),("original_primal_request_sha256",s(sha)),("seed_word",c0::word(1.0))]),
        request("QUIT",4,vec![])];
    let input=commands.iter().map(|x|x.encode()+"\n").collect::<String>();emit("Q14","stream_request",s(&input));
    let mut output=Vec::new();let r=protocol::run(Cursor::new(input.as_bytes()),&mut output,SOURCE,PROFILE);
    let text=String::from_utf8(output).unwrap();emit("Q14","stream_return",obj(vec![("stdout",s(&text)),("ok",V::Bool(r.is_ok()))]));assert!(r.is_ok());
    let lines=text.lines().map(|x|json::parse(x.as_bytes()).unwrap()).collect::<Vec<_>>();assert_eq!(lines.len(),4);
    assert_eq!(lines[3].get("counts").unwrap().get("forward_complete_returns").unwrap().uint().unwrap(),1);
    assert_eq!(lines[3].get("counts").unwrap().get("vjp_complete_returns").unwrap().uint().unwrap(),1);
}
#[test] fn q15_protocol_max_complete_gradients(){
    let mut x=fresh("Q15");let a=linear();let mut b=linear();b.coefficients[0]=0.6;
    send("Q15",&mut x,step(2,&a));send("Q15",&mut x,step(3,&b));
    let select=request("MAX_SELECT",4,vec![("primal_handles",V::A(vec![V::U(2),V::U(3)]))]);
    let max_sha=sha256::hex(select.encode().as_bytes());let out=send("Q15",&mut x,select);assert_eq!(out.get("chosen_index").unwrap().uint().unwrap(),1);
    let out=send("Q15",&mut x,request("MAX_VJP",5,vec![("session_handle",V::U(4)),
        ("original_max_request_sha256",s(max_sha)),("seed_word",c0::word(1.0))]));
    let child=out.get("children_bar_words").unwrap().array().unwrap();assert_eq!(child.len(),2);
    for row in child[0].array().unwrap(){for w in row.array().unwrap(){assert_eq!(protocol::f64_word(w).unwrap(),0.0);}}
    assert_eq!(out.get("coefficient_bar_words").unwrap().array().unwrap().len(),2);
    send("Q15",&mut x,request("QUIT",6,vec![]));
}
#[test] fn q16_lifecycle_binding_and_eof_rejections(){
    // Each rejected session is terminal. No request is silently repaired.
    for mode in 0..5{
        let mut x=fresh("Q16");let v=step(2,&linear());let primal_sha=sha256::hex(v.encode().as_bytes());send("Q16",&mut x,v);
        let (handle,sha)=if mode==0{(999,primal_sha.clone())}else if mode==1{(2,CONDITION.to_owned())}else{(2,primal_sha.clone())};
        let mut seq=3;
        if mode==2{send("Q16",&mut x,request("C0_VJP",3,vec![("session_handle",V::U(2)),
            ("original_primal_request_sha256",s(&primal_sha)),("seed_word",c0::word(1.0))]));seq=4;}
        let mut v=if mode==3{request("C0_STEP",3,vec![("conditioning_sha256",s(CONDITION)),("m",V::U(1))])}
            else{request("C0_VJP",seq,vec![("session_handle",V::U(handle)),("original_primal_request_sha256",s(sha)),("seed_word",c0::word(1.0))])};
        if mode==4{if let V::O(ref mut fields)=v{fields.insert("source_manifest_sha256".into(),s(CONDITION));}}
        let raw=v.encode();emit("Q16","rejected_request",s(&raw));let r=x.handle(raw.as_bytes());
        emit("Q16","rejection_return",obj(vec![("error",s(r.as_ref().err().copied().unwrap_or("UNEXPECTED_SUCCESS"))),
            ("failed",V::Bool(x.failed)),("counts",x.counts())]));assert!(r.is_err());assert!(x.failed);
        assert!(x.handle(request("QUIT",seq+1,vec![]).encode().as_bytes()).is_err());
    }
    for input in [String::new(),request("HELLO",1,vec![]).encode()+"\n",request("HELLO",1,vec![]).encode()]{
        let mut out=Vec::new();let r=protocol::run(Cursor::new(input.as_bytes()),&mut out,SOURCE,PROFILE);
        emit("Q16","stream_rejection",obj(vec![("stdin",s(input)),("stdout",s(String::from_utf8(out).unwrap())),
            ("error",s(r.as_ref().err().copied().unwrap_or("UNEXPECTED_SUCCESS")))]));assert!(r.is_err());
    }
    // Fixed bit word shown to keep signed-zero transport visible in this case.
    assert_eq!(signed(-0.0),"8000000000000000");
}
