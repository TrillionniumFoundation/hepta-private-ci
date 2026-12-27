//! New protocol; never accepts the existing scalar-worker schema.
use std::collections::{BTreeMap,BTreeSet};
use std::io::{BufRead,Read,Write};
use crate::{c0,json::{self,obj,s,V},sha256};

pub const REQUEST_SCHEMA:&str="ndu.multinoise.request.v1";
pub const RESPONSE_SCHEMA:&str="ndu.multinoise.response.v1";
pub const MAX_LINE:usize=32768;
pub const MAX_COMMANDS:u64=4096;
pub const MAX_CONTEXTS:usize=1024;
pub fn digest(x:&str)->Result<String,&'static str>{
    if x.len()!=64||!x.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b))||x.bytes().all(|b|b==b'0'){
        Err("CanonicalNonzeroSHA256")
    }else{Ok(x.into())}
}
pub fn f64_word(v:&V)->Result<f64,&'static str>{
    let s=v.string()?;
    if s.len()!=16||!s.bytes().all(|b|b.is_ascii_digit()||(b'a'..=b'f').contains(&b)){return Err("CanonicalF64Word");}
    let x=f64::from_bits(u64::from_str_radix(s,16).map_err(|_|"F64Word")?);
    if !x.is_finite(){return Err("NonFiniteInputWord");}Ok(x)
}
fn coefficient_words(v:&V)->Result<[f64;4],&'static str>{
    let a=v.array()?;if a.len()!=4{return Err("CoefficientShape");}
    Ok([f64_word(&a[0])?,f64_word(&a[1])?,f64_word(&a[2])?,f64_word(&a[3])?])
}
fn input(v:&V)->Result<c0::Input,&'static str>{
    let m=usize::try_from(v.get("m")?.uint()?).map_err(|_|"NoiseDimension")?;
    if !(1..=8).contains(&m){return Err("NoiseDimension");}
    let a=v.get("children_words")?.array()?;if a.len()!=m{return Err("ChildrenShape");}
    let mut children=Vec::with_capacity(m);
    for x in a{let row=x.array()?;if row.len()!=2{return Err("ChildPairShape");}
        children.push([f64_word(&row[0])?,f64_word(&row[1])?]);}
    Ok(c0::Input{m,kind:c0::Risk::parse(v.get("risk_kind")?.string()?)?,
        h:f64_word(v.get("h_word")?)?,coefficients:coefficient_words(v.get("coefficient_words")?)?,children})
}
#[derive(Clone)]
struct PrimalContext{request:String,conditioning:String,primal:c0::Primal,vjp_used:bool}
#[derive(Clone)]
struct MaxContext{request:String,handles:Vec<u64>,selection:c0::Selection,vjp_used:bool}
pub struct Reply{pub value:V,pub quit:bool,pub numerical_rejection:bool}
pub struct Session{
    pub source:String,pub profile:String,pub failed:bool,
    hello:bool,closed:bool,sequence:u64,primal:BTreeMap<u64,PrimalContext>,maxima:BTreeMap<u64,MaxContext>,
    forward_attempts:u64,forward_returns:u64,vjp_attempts:u64,vjp_returns:u64,max_returns:u64,
}
impl Session{
    pub fn new(source:&str,profile:&str)->Result<Self,&'static str>{
        Ok(Self{source:digest(source)?,profile:digest(profile)?,failed:false,hello:false,closed:false,sequence:0,
            primal:BTreeMap::new(),maxima:BTreeMap::new(),forward_attempts:0,forward_returns:0,
            vjp_attempts:0,vjp_returns:0,max_returns:0})
    }
    pub fn counts(&self)->V{obj(vec![("commands_received",V::U(self.sequence)),
        ("forward_attempts",V::U(self.forward_attempts)),("forward_complete_returns",V::U(self.forward_returns)),
        ("vjp_attempts",V::U(self.vjp_attempts)),("vjp_complete_returns",V::U(self.vjp_returns)),
        ("max_selection_returns",V::U(self.max_returns)),("primal_contexts",V::U(self.primal.len() as u64)),
        ("max_contexts",V::U(self.maxima.len() as u64)),
        ("counts_are_not_durable_ACKs",V::Bool(true))])}
    fn common(&self,operation:&str,request:&str)->Vec<(&'static str,V)>{
        vec![("schema",s(RESPONSE_SCHEMA)),("operation",s(operation)),("sequence",V::U(self.sequence)),
            ("request_sha256",s(request)),("source_manifest_sha256",s(&self.source)),
            ("profile_sha256",s(&self.profile)),("authority",s("DENY_ALL"))]
    }
    fn bound(&self,v:&V)->Result<(),&'static str>{
        if v.get("source_manifest_sha256")?.string()?!=self.source
            ||v.get("profile_sha256")?.string()?!=self.profile{return Err("CompiledSourceProfileMismatch");}Ok(())
    }
    fn context_room(&self)->Result<(),&'static str>{
        if self.primal.len()+self.maxima.len()>=MAX_CONTEXTS{Err("ContextCap")}else{Ok(())}
    }
    pub fn handle(&mut self,raw:&[u8])->Result<Reply,&'static str>{
        if self.failed{return Err("SessionAlreadyFailed");}
        if self.closed{return Err("SessionAlreadyClosed");}
        let result=(||{
            let v=json::parse(raw)?;
            if self.sequence>=MAX_COMMANDS||v.get("sequence")?.uint()?!=self.sequence+1{return Err("Sequence");}
            self.sequence+=1;
            if v.get("schema")?.string()?!=REQUEST_SCHEMA{return Err("NewSchemaRequired");}
            let operation=v.get("operation")?.string()?;let request=sha256::hex(raw);
            if !self.hello{
                v.keys(&["schema","operation","sequence","profile_sha256","source_manifest_sha256"])?;
                if operation!="HELLO"||self.sequence!=1{return Err("FirstHello");}self.bound(&v)?;
                self.hello=true;let mut out=self.common(operation,&request);
                out.extend(vec![("max_commands",V::U(MAX_COMMANDS)),("max_contexts",V::U(MAX_CONTEXTS as u64)),
                    ("max_line_bytes",V::U(MAX_LINE as u64)),("derivative_semantics",s(c0::SEMANTICS)),
                    ("HIA_float_kernel",V::Bool(false)),("status",s("HELLO_ACCEPTED"))]);
                return Ok(Reply{value:obj(out),quit:false,numerical_rejection:false});
            }
            match operation{
                "C0_STEP"=>{
                    v.keys(&["schema","operation","sequence","conditioning_sha256","profile_sha256","source_manifest_sha256",
                        "m","risk_kind","h_word","coefficient_words","children_words"])?;
                    self.bound(&v)?;self.context_room()?;
                    let conditioning=digest(v.get("conditioning_sha256")?.string()?)?;let input=input(&v)?;
                    self.forward_attempts+=1;let p=c0::forward(&input)?;self.forward_returns+=1;
                    let errors=p.checks();let rejected=!errors.is_empty();let mut out=self.common(operation,&request);
                    out.extend(p.fields());out.extend(vec![("conditioning_sha256",s(&conditioning)),
                        ("session_handle",if rejected{V::Null}else{V::U(self.sequence)}),
                        ("numerical_admitted",V::Bool(!rejected)),("admission_errors",V::A(errors.iter().map(|e|s(*e)).collect())),
                        ("status",s(if rejected{"COMPLETE_NUMERICAL_RETURN_REJECTED"}else{"COMPLETE_NUMERICAL_RETURN"}))]);
                    if !rejected{self.primal.insert(self.sequence,PrimalContext{request:request.clone(),conditioning,primal:p,vjp_used:false});}
                    Ok(Reply{value:obj(out),quit:false,numerical_rejection:rejected})
                }
                "C0_VJP"=>{
                    v.keys(&["schema","operation","sequence","profile_sha256","source_manifest_sha256",
                        "session_handle","original_primal_request_sha256","seed_word"])?;self.bound(&v)?;
                    let handle=v.get("session_handle")?.uint()?;let seed=f64_word(v.get("seed_word")?)?;
                    let ctx=self.primal.get(&handle).ok_or("UnknownPrimalHandle")?;
                    if ctx.vjp_used||v.get("original_primal_request_sha256")?.string()?!=ctx.request{return Err("PrimalHandleBindingOrUsed");}
                    self.vjp_attempts+=1;let pb=c0::vjp(&ctx.primal,seed)?;self.vjp_returns+=1;
                    let errors=pb.checks(&ctx.primal);let rejected=!errors.is_empty();let mut out=self.common(operation,&request);
                    out.extend(pb.fields());out.extend(vec![("session_handle",V::U(handle)),
                        ("original_primal_request_sha256",s(&ctx.request)),("conditioning_sha256",s(&ctx.conditioning)),
                        ("numerical_admitted",V::Bool(!rejected)),("admission_errors",V::A(errors.iter().map(|e|s(*e)).collect())),
                        ("status",s("COMPLETE_VJP_RETURN"))]);
                    if !rejected{self.primal.get_mut(&handle).ok_or("ContextLost")?.vjp_used=true;}
                    Ok(Reply{value:obj(out),quit:false,numerical_rejection:rejected})
                }
                "MAX_SELECT"=>{
                    v.keys(&["schema","operation","sequence","profile_sha256","source_manifest_sha256","primal_handles"])?;
                    self.bound(&v)?;self.context_room()?;
                    let a=v.get("primal_handles")?.array()?;if a.is_empty()||a.len()>8{return Err("MaxActionBound");}
                    let handles=a.iter().map(V::uint).collect::<Result<Vec<_>,_>>()?;
                    if handles.iter().copied().collect::<BTreeSet<_>>().len()!=handles.len(){return Err("DistinctActionContexts");}
                    let ctx=handles.iter().map(|h|self.primal.get(h).ok_or("UnknownActionContext")).collect::<Result<Vec<_>,_>>()?;
                    let selection=c0::select(&ctx.iter().map(|x|&x.primal).collect::<Vec<_>>())?;
                    let mut out=self.common(operation,&request);out.extend(selection.fields());
                    out.extend(vec![("session_handle",V::U(self.sequence)),("primal_handles",V::A(handles.iter().map(|x|V::U(*x)).collect())),
                        ("primal_request_sha256",V::A(ctx.iter().map(|x|s(&x.request)).collect())),
                        ("status",s("MAX_SELECTED")),("outside_fees_included",V::Bool(false))]);
                    self.maxima.insert(self.sequence,MaxContext{request:request.clone(),handles,selection,vjp_used:false});self.max_returns+=1;
                    Ok(Reply{value:obj(out),quit:false,numerical_rejection:false})
                }
                "MAX_VJP"=>{
                    v.keys(&["schema","operation","sequence","profile_sha256","source_manifest_sha256",
                        "session_handle","original_max_request_sha256","seed_word"])?;self.bound(&v)?;
                    let handle=v.get("session_handle")?.uint()?;let seed=f64_word(v.get("seed_word")?)?;
                    let max=self.maxima.get(&handle).ok_or("UnknownMaxHandle")?.clone();
                    if max.vjp_used||v.get("original_max_request_sha256")?.string()?!=max.request{return Err("MaxBindingOrUsed");}
                    let selected=max.handles[max.selection.winner];let ctx=self.primal.get(&selected).ok_or("SelectedPrimalMissing")?;
                    if ctx.vjp_used{return Err("SelectedPrimalVJPAlreadyUsed");}
                    self.vjp_attempts+=1;let pb=c0::vjp(&ctx.primal,seed)?;self.vjp_returns+=1;
                    let errors=pb.checks(&ctx.primal);let rejected=!errors.is_empty();let mut out=self.common(operation,&request);
                    out.extend(max.selection.fields());let m=ctx.primal.input.m;
                    let mut child=vec![vec![[0.0;2];m];max.handles.len()];let mut coef=vec![[0.0;4];max.handles.len()];
                    child[max.selection.winner]=pb.children.clone();coef[max.selection.winner]=pb.coefficients;
                    out.extend(vec![("session_handle",V::U(handle)),("selected_primal_handle",V::U(selected)),
                        ("original_max_request_sha256",s(&max.request)),("seed_word",c0::word(seed)),
                        ("children_bar_words",V::A(child.iter().map(|x|c0::pairs(x)).collect())),
                        ("coefficient_bar_words",V::A(coef.iter().map(|x|c0::words(x)).collect())),
                        ("selected_vjp",obj(pb.fields())),("numerical_admitted",V::Bool(!rejected)),
                        ("admission_errors",V::A(errors.iter().map(|e|s(*e)).collect())),("status",s("COMPLETE_MAX_BRANCH_VJP_RETURN"))]);
                    if !rejected{self.maxima.get_mut(&handle).ok_or("ContextLost")?.vjp_used=true;
                        self.primal.get_mut(&selected).ok_or("ContextLost")?.vjp_used=true;}
                    Ok(Reply{value:obj(out),quit:false,numerical_rejection:rejected})
                }
                "QUIT"=>{
                    v.keys(&["schema","operation","sequence"])?;let mut out=self.common(operation,&request);
                    out.extend(vec![("status",s("QUIT_ACCEPTED")),("counts",self.counts())]);
                    Ok(Reply{value:obj(out),quit:true,numerical_rejection:false})
                }
                _=>Err("UnsupportedOperation")
            }
        })();
        if result.as_ref().map(|r|r.numerical_rejection).unwrap_or(true){self.failed=true;}
        if result.as_ref().map(|r|r.quit).unwrap_or(false){self.closed=true;}
        result
    }
}
pub fn run(mut input:impl BufRead,mut output:impl Write,source:&str,profile:&str)->Result<(),&'static str>{
    let mut session=Session::new(source,profile)?;
    for _ in 0..MAX_COMMANDS{
        let mut raw=Vec::new();let n=input.by_ref().take((MAX_LINE+1) as u64).read_until(b'\n',&mut raw).map_err(|_|"InputIO")?;
        let complete=raw.last()==Some(&b'\n');
        let bounded=n>0&&n<=MAX_LINE&&complete&&!raw.contains(&b'\r');
        let body=if complete{&raw[..raw.len()-1]}else{&raw[..]};
        let result=if bounded{session.handle(body)}else{Err(if n==0{"MissingQuit"}else{"BoundedLFLineRequired"})};
        match result{
            Ok(reply)=>{
                let line=reply.value.encode()+"\n";if line.len()>MAX_LINE{return Err("OutputCap");}
                output.write_all(line.as_bytes()).map_err(|_|"OutputIO")?;output.flush().map_err(|_|"OutputFlush")?;
                if reply.numerical_rejection{return Err("NumericalReturnRejected");}
                if reply.quit{return Ok(());}
            }
            Err(error)=>{
                let line=obj(vec![("schema",s(RESPONSE_SCHEMA)),("operation",s("ERROR")),
                    ("status",s("REJECTED_STOP")),("error_code",s(error)),("request_sha256",s(sha256::hex(body))),
                    ("received_bytes",V::U(raw.len() as u64)),("complete_bounded_request",V::Bool(bounded)),
                    ("source_manifest_sha256",s(source)),("profile_sha256",s(profile)),("counts",session.counts()),
                    ("authority",s("DENY_ALL"))]).encode()+"\n";
                output.write_all(line.as_bytes()).map_err(|_|"ErrorOutputIO")?;output.flush().map_err(|_|"ErrorOutputFlush")?;
                return Err(error);
            }
        }
    }
    Err("CommandCapWithoutQuit")
}
