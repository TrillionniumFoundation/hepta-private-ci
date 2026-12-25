from __future__ import annotations
import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import hepta_typed_callers as h
import hepta_caller_nominal as n
import verify_hepta_callers as v

LEGACY_CASES = json.loads("[{\"id\":\"cross_module_type_alias\",\"index\":{\"a.rs\":\"type Alias = Owner;\",\"b.rs\":\"struct Alias; impl Alias { fn mutate(&self) {} } fn caller(x: Alias) { x.mutate(); }\"},\"code\":\"struct Alias; impl Alias { fn mutate(&self) {} } fn caller(x: Alias) { x.mutate(); }\"},{\"id\":\"qualified_getter_owner_homonym\",\"index\":{\"a.rs\":\"struct Holder; impl Holder { fn owner(&self) -> &Owner { todo!() } }\",\"b.rs\":\"fn caller(w: other::Holder) { w.owner().mutate(); }\"},\"code\":\"fn caller(w: other::Holder) { w.owner().mutate(); }\"},{\"id\":\"qualified_generic_trait_homonym\",\"index\":{\"a.rs\":\"trait Access { fn owner(&self) -> &Owner; }\",\"b.rs\":\"fn caller<T: other::Access>(w: T) { w.owner().mutate(); }\"},\"code\":\"fn caller<T: other::Access>(w: T) { w.owner().mutate(); }\"},{\"id\":\"actual_ambiguous_return_rejected\",\"index\":{\"a.rs\":\"struct Holder; impl Holder { fn owner(&self) -> &Owner { todo!() } }\",\"b.rs\":\"struct Holder; impl Holder { fn owner(&self) -> &Other { todo!() } } fn caller(w: Holder) { w.owner().mutate(); }\"},\"code\":\"fn caller(w: Holder) { w.owner().mutate(); }\"}]")

def exercise_bounded_cases(record):
    for c in LEGACY_CASES:
     record(c['id'],lambda c=c:h.has_authority_call(c['code'],'Owner','mutate',h.authority_fields(c['index'],'Owner')),False)
    for name,code in [('constructor','fn caller(x:&Owner) { let y=other::Owner::new(); y.mutate(); }'),('literal','fn caller(x:&Owner) { let y=other::Owner {}; y.mutate(); }'),('import','use other::Owner; fn caller(x:&Owner) { x.mutate(); }')]:
     record(name,lambda code=code:h.has_authority_call(code,'Owner','mutate',h.authority_fields({'b.rs':code},'Owner')),False)
    base={'x/src/lib.rs':'pub mod a; pub mod b; pub mod other;',
    'x/src/a.rs':'pub struct Owner; impl Owner { pub fn mutate(&self){} pub fn new()->Self{Self} pub fn other()->crate::other::Owner{todo!()} } pub struct Holder; impl Holder { pub fn owner(&self)->&Owner{todo!()} } pub trait Access {fn owner(&self)->&Owner;}',
    'x/src/other.rs':'pub struct Owner; impl Owner {pub fn mutate(&self){}} pub struct Holder; impl Holder {pub fn owner(&self)->&Owner{todo!()}} pub trait Access {fn owner(&self)->&Owner;}'}
    cases=[
    ('approved_import','use crate::a::Owner; fn f(x:&Owner){x.mutate();}',True),
    ('wrong_import','use crate::other::Owner; fn f(x:&Owner){x.mutate();}',False),
    ('approved_alias','use crate::a::Owner as Alias; fn f(x:&Alias){x.mutate();}',True),
    ('wrong_alias','use crate::other::Owner as Alias; fn f(x:&Alias){x.mutate();}',False),
    ('approved_ufcs','fn f(){crate::a::Owner::mutate();}',True),
    ('wrong_ufcs','fn f(){crate::other::Owner::mutate();}',False),
    ('approved_getter','use crate::a::Holder; fn f(x:&Holder){x.owner().mutate();}',True),
    ('wrong_getter','use crate::other::Holder; fn f(x:&Holder){x.owner().mutate();}',False),
    ('approved_trait','use crate::a::Access; fn f<T:Access>(x:&T){x.owner().mutate();}',True),
    ('wrong_trait','use crate::other::Access; fn f<T:Access>(x:&T){x.owner().mutate();}',False),
    ('approved_generic_field','use crate::a::Access; struct G<T:Access>{x:T} impl<T:Access> G<T>{ fn f(&self){self.x.owner().mutate();}}',True),
    ('wrong_generic_field','use crate::other::Access; struct G<T:Access>{x:T} impl<T:Access> G<T>{ fn f(&self){self.x.owner().mutate();}}',False),
    ('approved_type_alias','type Alias=crate::a::Owner; fn f(x:&Alias){x.mutate();}',True),
    ('wrong_type_alias','type Alias=crate::other::Owner; fn f(x:&Alias){x.mutate();}',False),
    ('unknown_qualified','fn f(x:&missing::Owner){x.mutate();}',False),
    ('unknown_unqualified','fn f(x:&Owner){x.mutate();}',False),
    ('wrong_constructor','fn f(){let x=crate::other::Owner::new();x.mutate();}',False),
    ('approved_constructor','fn f(){let x=crate::a::Owner::new();x.mutate();}',True),
    ('wrong_struct_literal','fn f(){let x=crate::other::Owner{};x.mutate();}',False),
    ('same_spelling_struct','struct Owner;fn f(x:&Owner){x.mutate();}',False),
    ('nested_shadow','use crate::a::Owner;fn f(){use crate::other::Owner;let x=Owner::new();x.mutate();}',False),
    ('glob_import','use crate::a::*;fn f(x:&Owner){x.mutate();}',True),
    ('ambiguous_globs','use crate::a::*;use crate::other::*;fn f(x:&Owner){x.mutate();}',False),
    ]
    cases += [["factory_returns_other","use crate::a::Owner;fn f(){let x=Owner::other();x.mutate();}",False],["generic_target_shadow","use crate::a::Owner;fn f<Owner>(x:&Owner){x.mutate();}",False],["inner_local_type","use crate::a::Owner;fn f(){struct Owner;let x=Owner{};x.mutate();}",False],["closed_block_shadow","use crate::a::Owner;fn f(x:&Owner){{let x=crate::other::Owner{};}x.mutate();}",True],["nested_module_wrong","use crate::a::Owner;mod inner{mod child{use crate::other::Owner;fn f(x:&Owner){x.mutate();}}}",False]]
    cases += [('outer_binding_nested_block','use crate::a::Owner;fn f(){let x=Owner::new();if true{x.mutate();}}',True),('inner_binding_closed_scope','use crate::a::Owner;fn f(){if true{let x=Owner::new();}x.mutate();}',False)]
    for name,code,expect in cases:
     def call(code=code):
      raw={**base,'x/src/b.rs':code};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      m=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(m,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,call,expect)
    module_cases=[
    ('nonmod_explicit_file_directory',{'x/src/lib.rs':'mod owner; mod outer;','x/src/owner.rs':'pub struct Owner;','x/src/outer.rs':'#[path="child.rs"] mod child;','x/src/child.rs':'use crate::owner::Owner;fn f(x:&Owner){x.mutate();}'},'x/src/child.rs',True),
    ('nonmod_wrong_directory',{'x/src/lib.rs':'mod owner; mod outer;','x/src/owner.rs':'pub struct Owner;','x/src/outer.rs':'#[path="child.rs"] mod child;','x/src/outer/child.rs':'use super::super::owner::Owner;fn f(x:&Owner){x.mutate();}'},'x/src/outer/child.rs',False),
    ('inline_nonmod_directory',{'x/src/lib.rs':'mod owner;mod outer;','x/src/owner.rs':'pub struct Owner;','x/src/outer.rs':'mod inner {#[path="child.rs"] mod child;}','x/src/outer/inner/child.rs':'use crate::owner::Owner;fn f(x:&Owner){x.mutate();}'},'x/src/outer/inner/child.rs',True),
    ('inline_explicit_override',{'x/src/lib.rs':'mod owner;#[path="renamed"] mod outer { #[path="child.rs"] mod child;}','x/src/owner.rs':'pub struct Owner;','x/src/renamed/child.rs':'use super::super::owner::Owner;fn f(x:&Owner){x.mutate();}'},'x/src/renamed/child.rs',True),
    ('inline_wrong_override',{'x/src/lib.rs':'mod owner;#[path="renamed"] mod outer { #[path="child.rs"] mod child;}','x/src/owner.rs':'pub struct Owner;','x/src/outer/child.rs':'use super::super::owner::Owner;fn f(x:&Owner){x.mutate();}'},'x/src/outer/child.rs',False)]
    for name,raw,path,expected in module_cases:
     def module_call(raw=raw,path=path):
      index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/owner.rs',))
      return h.has_authority_call(index[path],'Owner','mutate',fields,source_path=path)
     record(name,module_call,expected)
    
    variant_cases=[
    ('cfg_tuple_variant_preserves_next_type','enum Store { Real, #[cfg(test)] Test(u8), } pub struct Owner;','use super::*;impl Owner{fn f(&self){self.mutate();}}',True),
    ('cfg_unit_variant_preserves_next_type','enum Store { Real, #[cfg(test)] Test, } pub struct Owner;','use super::*;impl Owner{fn f(&self){self.mutate();}}',True),
    ('cfg_final_tuple_preserves_parent_brace','enum Store { Real, #[cfg(test)] Test(u8) } pub struct Owner;','use super::*;impl Owner{fn f(&self){self.mutate();}}',True),
    ('cfg_tuple_does_not_approve_other','enum Store { Real, #[cfg(test)] Test(u8), } pub struct Owner;','use crate::other::Owner;impl Owner{fn f(&self){self.mutate();}}',False),
    ('cfg_test_struct_not_production','#[cfg(test)] pub struct Owner;','use super::*;impl Owner{fn f(&self){self.mutate();}}',False),
    ]
    for name,parent,child,expected in variant_cases:
     def variant_call(parent=parent,child=child):
      raw={'x/src/lib.rs':'mod parent;mod other;','x/src/parent.rs':parent+'\n#[path="transport.rs"] mod transport;','x/src/transport.rs':child,'x/src/other.rs':'pub struct Owner;'}
      index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/parent.rs',))
      return h.has_authority_call(index['x/src/transport.rs'],'Owner','mutate',fields,source_path='x/src/transport.rs')
     record(name,variant_call,expected)
    clone_cases=[
     ('derived_clone_known','#[derive(Clone)] pub struct Owner;','use crate::a::Owner;struct Host{owner:Owner}impl Host{fn f(&self){let x=self.owner.clone();x.mutate();}}',True),
     ('custom_clone_other','pub struct Owner;impl Owner{fn clone(&self)->crate::other::Owner{todo!()}}','use crate::a::Owner;fn f(owner:&Owner){let x=owner.clone();x.mutate();}',False),
     ('opaque_clone_unknown','pub struct Owner;','use crate::a::Owner;fn f(owner:&Owner){let x=owner.clone();x.mutate();}',False),
     ('nested_initializer_known','pub struct Owner;','use crate::a::Owner;fn f(x:&Owner){let y=task::run(move||{let guard=0;x.mutate();});}',True),
     ('nested_initializer_foreign','pub struct Owner;','use crate::other::Owner;fn f(x:&Owner){let y=task::run(move||{let guard=0;x.mutate();});}',False),
    ]
    for name,parent,caller,expected in clone_cases:
     def clone_call(parent=parent,caller=caller):
      raw={**base,'x/src/a.rs':parent,'x/src/b.rs':caller};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,clone_call,expected)
    
    
    finite_cases=[
    ('typed_closure_owner','pub struct Owner;','use crate::a::Owner;fn f(){run(move |x:&Owner|{x.mutate();});}',True),
    ('typed_closure_foreign','pub struct Owner;','use crate::other::Owner;fn f(){run(move |x:&Owner|{x.mutate();});}',False),
    ('untyped_closure_shadow','pub struct Owner;','use crate::a::Owner;fn f(x:&Owner){run(move |x|{x.mutate();});}',False),
    ('typed_closure_local_shadow','pub struct Owner;','use crate::a::Owner;fn f(){run(move |x:&Owner|{let x=crate::other::Owner{};x.mutate();});}',False),
    ('mut_parameter_owner','pub struct Owner;','use crate::a::Owner;fn f(mut x:Owner){x.mutate();}',True),
    ('generic_owner_outer','pub struct Owner<T>(T);','use crate::a::Owner;fn f(x:&Owner<u8>){x.mutate();}',True),
    ('generic_foreign_outer','pub struct Owner;','use crate::a::Owner;struct Wrapper<T>(T);fn f(x:&Wrapper<Owner>){x.mutate();}',False),
    ('option_validated_chain','pub struct Owner;pub struct Lease{pub owner:Owner}','use crate::a::Lease;struct Issuer{lease:Option<Lease>}fn f(x:&Issuer){let y=&x.lease.as_ref().ok_or_else(||missing())?.owner;y.mutate();}',True),
    ('option_other_chain','pub struct Owner;','use crate::other::Owner;struct Issuer{lease:Option<Owner>}fn f(x:&Issuer){let y=x.lease.as_ref().ok_or_else(||missing())?;y.mutate();}',False),
    ('custom_option_not_unwrapped','pub struct Owner;','use crate::a::Owner;struct Option<T>(T);struct Issuer{lease:Option<Owner>}fn f(x:&Issuer){let y=x.lease.as_ref().ok_or_else(||missing())?;y.mutate();}',False),
    ('cfg_expression_arm_preserves_following_type','enum Clock{Native,#[cfg(test)]Test(u8)}impl Clock{fn now(&self)->u8{match self{Self::Native=>1,#[cfg(test)]Self::Test(x)=>*x,}}}pub struct Owner;','use crate::a::Owner;fn f(x:&Owner){x.mutate();}',True),
    ]
    for name,parent,caller,expected in finite_cases:
     def finite_call(parent=parent,caller=caller):
      raw={**base,'x/src/a.rs':parent,'x/src/b.rs':caller};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,finite_call,expected)
    
    
    more=[
     ('typed_match_closure','pub struct Owner<T>(T);','use crate::a::Owner;fn f(){run(move |x:&Owner<u8>, y| match y {true=>x.mutate(),false=>()});}',True),
     ('destructure_self_owner','pub struct Owner;','use crate::a::Owner;struct Host{owner:Owner,other:crate::other::Owner}impl Host{fn f(&self){let Self{owner,other,..}=self;owner.mutate();}}',True),
     ('destructure_self_foreign','pub struct Owner;','use crate::a::Owner;struct Host{owner:Owner,other:crate::other::Owner}impl Host{fn f(&self){let Self{owner,other,..}=self;other.mutate();}}',False),
     ('split_foreign_field','pub struct Owner;struct H{owner:Owner}pub struct Elsewhere{pub field:crate::other::Owner}','use crate::a::{Owner,Elsewhere};fn f(x:&Owner,y:&Elsewhere){y.field.mutate();}',False),
    ]
    for name,parent,caller,expected in more:
     def more_call(parent=parent,caller=caller):
      raw={**base,'x/src/a.rs':parent,'x/src/b.rs':caller};lexical={p:v._strip_rust_non_code(c) for p,c in raw.items()};index={p:v._strip_cfg_test_items(c) for p,c in lexical.items()}
      model=n.NominalIndex(index,raw,{'x':'x'},all_sources=lexical);fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,more_call,expected)
    for name,impl,expected in [('full_impl_self_path','impl crate::a::Owner {fn work(&self){self.mutate();}}',True),('explicit_impl_alias','use crate::a::Owner as Host;impl Host{fn work(&self){self.mutate();}}',True)]:
     def impl_call(impl=impl):
      raw={**base,'x/src/b.rs':impl};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/b.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,impl_call,expected)
    for name,root,expected in [('test_only_child','mod a;#[cfg(test)] mod b;',False),('also_production_child','mod a;mod b;#[cfg(test)] #[path="b.rs"] mod tests;',True)]:
     def cfg_call(root=root):
      raw={**base,'x/src/lib.rs':root,'x/src/b.rs':'use crate::a::Owner;fn f(x:&Owner){x.mutate();}'};lexical={p:v._strip_rust_non_code(c) for p,c in raw.items()};index={p:v._strip_cfg_test_items(c) for p,c in lexical.items()}
      model=n.NominalIndex(index,raw,{'x':'x'},all_sources=lexical);fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,cfg_call,expected)
    
    
    for name,caller,dependencies,expected in [
     ('external_same_basename','use external_dep::Owner;fn f(x:&Owner){x.mutate();}',{'x':{'external_dep':{'external_dep'}}},False),
     ('unlisted_dependency_refused','use external_dep::Owner;fn f(x:&Owner){x.mutate();}',{'x':{}},False),
     ('renamed_workspace_dependency','use owner_alias::Owner;fn f(x:&Owner){x.mutate();}',{'x':{'owner_alias':{'owner_pkg'}}},True),
    ]:
     def external_call(caller=caller,dependencies=dependencies):
      raw={'owner/src/lib.rs':'pub struct Owner;','x/src/lib.rs':'mod b;','x/src/b.rs':caller};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'owner':'owner_pkg','x':'x'},dependencies=dependencies);fields=h.nominal_authority_fields(model,'Owner',('owner/src/lib.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,external_call,expected)
    for name,caller,expected in [
     ('std_options_inherent_chain','use std::fs::OpenOptions;use crate::a::Owner;fn f(x:&Owner){OpenOptions::new().read(true).open(path);}',False),
     ('std_options_extension_chain','use std::fs;use crate::a::Owner;fn f(x:&Owner){use std::os::windows::fs::OpenOptionsExt;fs::OpenOptions::new().read(true).custom_flags(1).open(path);}',False),
     ('custom_options_returns_owner','use std::fs::OpenOptions;use crate::a::Owner;trait Custom{fn custom_flags(&self,x:u32)->Owner;}impl Custom for OpenOptions{fn custom_flags(&self,x:u32)->Owner{todo!()}}fn f(x:&Owner){OpenOptions::new().custom_flags(1).open(path);}',True),
     ('unknown_options_extension','use std::fs::OpenOptions;use crate::a::Owner;fn f(x:&Owner){OpenOptions::new().mystery().open(path);}',False),
    ]:
     def options_call(caller=caller):
      raw={**base,'x/src/b.rs':caller};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','open',fields,source_path='x/src/b.rs')
     record(name,options_call,expected)
    
    
    for name,caller,expected in [
     ('option_match_target','use crate::a::Owner;fn f(x:Option<&Owner>,flag:bool){match(flag,x){(true,Some(value))=>value.mutate(),_=>()}}',True),
     ('option_match_shadow_name','use crate::a::Owner;fn f(x:Option<&Owner>,flag:bool){match(flag,x){(true,Some(x))=>x.mutate(),_=>()}}',True),
     ('option_match_other','use crate::other::Owner;fn f(x:Option<&Owner>,flag:bool){match(flag,x){(true,Some(value))=>value.mutate(),_=>()}}',False),
     ('option_match_unknown_refuses','use crate::a::Owner;fn f(x:Opaque,known:&Owner){match x {Some(value)=>value.mutate(),_=>()}}',False),
     ('option_match_body_shadow_other','use crate::a::Owner;fn f(x:Option<&Owner>,other:&crate::other::Owner){match x {Some(value)=>{let value=other;value.mutate()},_=>()}}',False),
     ('option_match_body_shadow_target','use crate::a::Owner;fn f(x:Option<&crate::other::Owner>,known:&Owner){match x {Some(value)=>{let value=known;value.mutate()},_=>()}}',True),
     ('result_match_target','use crate::a::Owner;fn f(x:Result<&Owner,()>){match x {Ok(value)=>value.mutate(),_=>()}}',True),
     ('container_dot_refuses','use crate::a::Owner;fn f(x:Option<&Owner>){x.mutate();}',False),
    ]:
     def option_call(caller=caller):
      raw={**base,'x/src/b.rs':caller};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,option_call,expected)
    
    
    for name,caller,expected in [
     ('dyn_other_trait','use crate::a::Owner;trait Other{fn mutate(&self);}fn f(x:std::sync::Arc<dyn Other>,a:&Owner){x.mutate();}',False),
     ('dyn_authority_trait','use crate::a::Owner;fn f(x:std::sync::Arc<dyn Owner>){x.mutate();}',True),
     ('dyn_other_with_auto','use crate::a::Owner;trait Other{fn mutate(&self);}fn f(x:std::sync::Arc<dyn Other+Send+Sync>,a:&Owner){x.mutate();}',False),
     ('dyn_unproved_multiple','use crate::a::Owner;trait Other{fn mutate(&self);}fn f(x:std::sync::Arc<dyn Owner+Other>){x.mutate();}',False),
    ]:
     def dyn_call(caller=caller):
      raw={**base,'x/src/a.rs':'pub trait Owner{fn mutate(&self);}','x/src/b.rs':caller};index={p:v._strip_cfg_test_items(v._strip_rust_non_code(c)) for p,c in raw.items()}
      model=n.NominalIndex(index,raw,{'x':'x'});fields=h.nominal_authority_fields(model,'Owner',('x/src/a.rs',))
      return h.has_authority_call(index['x/src/b.rs'],'Owner','mutate',fields,source_path='x/src/b.rs')
     record(name,dyn_call,expected)
    
    

class NominalReceiverTests(unittest.TestCase):
    def check_call(self, caller, *, declaration=None, root="pub mod a;pub mod b;pub mod other;"):
        raw = {
            "x/src/lib.rs": root,
            "x/src/a.rs": declaration or "pub struct Owner;impl Owner{pub fn mutate(&self){}}",
            "x/src/other.rs": "pub struct Other;impl Other{pub fn mutate(&self){}}",
            "x/src/b.rs": caller,
        }
        lexical = {p: v._strip_rust_non_code(c) for p, c in raw.items()}
        index = {p: v._strip_cfg_test_items(c) for p, c in lexical.items()}
        model = n.NominalIndex(index, raw, {"x":"x"}, all_sources=lexical)
        fields = h.nominal_authority_fields(model, "Owner", ("x/src/a.rs",))
        return h.has_authority_call(index["x/src/b.rs"], "Owner", "mutate", fields, source_path="x/src/b.rs")

    def test_preserved_bounded_nominal_cases(self):
        results = []
        def record(name, fn, expected):
            with self.subTest(case=name):
                try:
                    observed = fn()
                except (ValueError, RuntimeError):
                    observed = "unresolved"
                if expected:
                    self.assertIs(observed, True)
                else:
                    self.assertIn(observed, (False, "unresolved"))
                results.append(name)
        exercise_bounded_cases(record)
        self.assertEqual(len(results), 90)

    def test_unknown_type_and_ambiguous_import_refuse(self):
        for code in [
            "fn f(x:&missing::Owner){x.mutate();}",
            "use crate::a::*;use other_mod::*;mod other_mod{pub struct Owner;}fn f(x:&Owner){x.mutate();}",
        ]:
            with self.subTest(code=code), self.assertRaises(h.UnresolvedTypedReceiver):
                self.check_call(code)

    def test_io_result_self_preserves_constructor_identity(self):
        decl = "use std::io;pub struct Owner;impl Owner{pub fn make()->io::Result<Self>{todo!()}pub fn mutate(&self){}}"
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(){let x=Owner::make()?;x.mutate();}", declaration=decl))

    def test_same_named_result_does_not_unwrap(self):
        decl = "pub struct Result<T>{v:T}pub struct Owner;impl Owner{pub fn make()->Result<Self>{todo!()}pub fn mutate(&self){}}"
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.check_call("use crate::a::Owner;fn f(){let x=Owner::make()?;x.mutate();}", declaration=decl)

    def test_let_else_binding_uses_the_actual_inner_type(self):
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(x:Option<&Owner>){let Some(y)=x else{return;};y.mutate();}"))
        self.assertFalse(self.check_call("use crate::a::Owner;use crate::other::Other;fn f(x:&Owner,item:Option<&Other>){let Some(x)=item else{return;};x.mutate();}"))

    def test_let_else_body_preserves_its_real_outer_or_local_binding(self):
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Option<&crate::other::Other>){let Some(x)=item else{x.mutate();return;};}"))
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(owner:&Owner,item:Option<&crate::other::Other>){let Some(snapshot)=item else{let context:&Owner=owner;context.mutate();return;};}"))
        self.assertFalse(self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Option<&crate::other::Other>){let Some(x)=item else{return;};x.mutate();}"))

    def test_let_else_pattern_does_not_exist_inside_failure_branch(self):
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.check_call("use crate::a::Owner;fn f(item:Option<&Owner>){let Some(x)=item else{x.mutate();return;};}")

    def test_let_else_unknown_inner_refuses(self):
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Opaque){let Some(x)=item else{return;};x.mutate();}")

    def test_pattern_shadows_do_not_reuse_authority_parameter(self):
        cases = [
            ("for", "for x in items{x.mutate();}", "items:Vec<crate::other::Other>", "unresolved"),
            ("if-let", "if let Some(x)=item{x.mutate();}", "item:Option<&crate::other::Other>", False),
            ("match", "match item{Some(x)=>{x.mutate();},None=>{}}", "item:Option<&crate::other::Other>", False),
            ("closure", "let call=|x:&crate::other::Other|{x.mutate();};", "", False),
        ]
        for name, body, arg, expected in cases:
            code = "use crate::a::Owner;fn f(x:&Owner" + (","+arg if arg else "") + "){" + body + "}"
            with self.subTest(case=name):
                if expected == "unresolved":
                    with self.assertRaises(h.UnresolvedTypedReceiver):self.check_call(code)
                else:self.assertIs(self.check_call(code), expected)

    def test_conditional_target_and_closed_loop_scope(self):
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(item:Option<&Owner>){if let Some(x)=item{x.mutate();}}"))
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(x:&Owner,items:Vec<crate::other::Other>){for x in items{}x.mutate();}"))

    def test_let_chain_shadow_and_else_keep_distinct_bindings(self):
        self.assertFalse(self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Option<&crate::other::Other>){if true && let Some(x)=item{x.mutate();}}"))
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Option<&crate::other::Other>){if true && let Some(x)=item{}else{x.mutate();}}"))
        self.assertFalse(self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Option<&crate::other::Other>){while true && let Some(x)=item{x.mutate();}}"))

    def test_let_chain_target_and_unknown_remain_explicit(self):
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(item:Option<&Owner>){if true && let Some(x)=item{x.mutate();}}"))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.check_call("use crate::a::Owner;fn f(x:&Owner,item:Opaque){if true && let Some(x)=item{x.mutate();}}")

    def test_nested_optional_holder_is_not_prefiltered(self):
        code = "use crate::a::Outer;impl Outer{fn f(&self){let pinned=self.slot.as_ref().ok_or_else(||todo!())?;let verifier=&pinned.held;verifier.mutate();}}"
        decl = "pub struct Owner;impl Owner{pub fn mutate(&self){}}pub struct Holder{held:Owner}pub struct Outer{slot:Option<Holder>}"
        self.assertTrue(self.check_call(code, declaration=decl))
        other = "pub struct Owner;impl Owner{pub fn mutate(&self){}}pub struct Holder{held:crate::other::Other}pub struct Outer{slot:Option<Holder>}"
        self.assertFalse(self.check_call(code, declaration=other))

    def test_macro_use_derive_is_unproved_in_child_module(self):
        root = "#[macro_use]extern crate custom_derives;pub mod a;pub mod b;pub mod other;"
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.check_call("use crate::a::Owner;fn f(x:&Owner){x.clone().mutate();}", declaration="#[derive(Clone)]pub struct Owner;impl Owner{pub fn mutate(&self){}}", root=root)

    def test_explicit_clone_signature_retains_its_real_return_type(self):
        root = "#[macro_use]extern crate custom_derives;pub mod a;pub mod b;pub mod other;"
        self.assertTrue(self.check_call("use crate::a::Owner;fn f(x:&Owner){x.clone().mutate();}", declaration="pub struct Owner;impl Owner{pub fn clone(&self)->Self{todo!()}pub fn mutate(&self){}}",root=root))

    def bin_call(self, path, body, config, *, helper=False):
        raw = {
            "x/src/lib.rs": "pub struct Owner;impl Owner{pub fn mutate(&self){}}",
            path: body,
        }
        if helper:
            raw["x/src/main.rs"] = "mod helper;"
        index = {p:v._strip_cfg_test_items(v._strip_rust_non_code(c))for p,c in raw.items()}
        docs = {"x":config}
        library_name = config.get("lib",{}).get("name",config["package"]["name"]).replace("-","_")
        model = n.NominalIndex(index,raw,{"x":library_name},dependencies=n.cargo_dependency_routes(docs),binary_roots=n.cargo_binary_roots(docs,index))
        fields = h.nominal_authority_fields(model,"Owner",("x/src/lib.rs",))
        return h.has_authority_call(index[path],"Owner","mutate",fields,source_path=path)

    def test_actual_cargo_bin_library_routes(self):
        cfg={"package":{"name":"owner-pkg"}}
        code="use owner_pkg::Owner;fn f(x:&Owner){x.mutate();}"
        self.assertTrue(self.bin_call("x/src/main.rs",code,cfg))
        self.assertTrue(self.bin_call("x/src/bin/tool.rs",code,cfg))
        self.assertTrue(self.bin_call("x/src/helper.rs",code,cfg,helper=True))
        cfg={"package":{"name":"owner-pkg","autobins":False},"bin":[{"path":"entry.rs"}],"lib":{"name":"renamed_owner"}}
        self.assertTrue(self.bin_call("x/entry.rs","use renamed_owner::Owner;fn f(x:&Owner){x.mutate();}",cfg))

    def test_disabled_or_unregistered_bin_does_not_gain_library_alias(self):
        code="use owner_pkg::Owner;fn f(x:&Owner){x.mutate();}"
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.bin_call("x/src/main.rs",code,{"package":{"name":"owner-pkg","autobins":False}})
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.bin_call("x/rogue.rs",code,{"package":{"name":"owner-pkg"}})

class SuccessorReferenceTests(unittest.TestCase):
    old = "struct TypedOwner; fn check() { original_guard(); }\n"
    live = "struct TypedOwner; fn check() { strict_guard(); original_guard(); }\n"

    def fixture(self):
        path = Path(__file__).with_name("caller_successor_boundary_tests.py")
        spec = importlib.util.spec_from_file_location("reference_fixture",path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name]=module
        spec.loader.exec_module(module)
        root,target,row=module.SuccessorBoundaryTests.fixture(self)
        ref={"protected_successor_ref":row["guard_successor"]["rule_id"]}
        data={"protected_file":[row],"boundary":[{"definition_successor":ref}]}
        return root,target,row,data

    def verify(self,root,row,data):
        resolved=v._resolve_successor_references(data)["boundary"][0]["definition_successor"]
        v._verify_successor(root,resolved,lambda text:v._required_markers(text,("original_guard();",),"original"),row["path"])

    def test_exact_reference_checks_history_and_live(self):
        root,target,row,data=self.fixture()
        self.verify(root,row,data)
        target.write_text(self.live.replace("strict_guard();",""))
        with self.assertRaisesRegex(v.VerificationFailure,"drift"):
            self.verify(root,row,data)

    def test_unknown_and_open_reference_shapes_refuse(self):
        for ref in [
            {"protected_successor_ref":"missing"},
            {"protected_successor_ref":"fixture-original-guard","ignore_live":True},
        ]:
            root,target,row,data=self.fixture()
            data["boundary"][0]["definition_successor"]=ref
            with self.assertRaises(v.VerificationFailure):self.verify(root,row,data)

    def test_duplicate_record_id_is_ambiguous(self):
        root,target,row,data=self.fixture()
        data["protected_file"].append(copy.deepcopy(row))
        with self.assertRaisesRegex(v.VerificationFailure,"ambiguous"):
            self.verify(root,row,data)

    def test_history_cannot_substitute_for_wrong_live_path(self):
        root,target,row,data=self.fixture()
        data=v._resolve_successor_references(data)
        record=data["boundary"][0]["definition_successor"]
        with self.assertRaisesRegex(v.VerificationFailure,"declared live path"):
            v._verify_successor(root,record,lambda text:None,"codex-rs/other/src/lib.rs")

    def test_live_success_does_not_erase_original_constraint(self):
        root,target,row,data=self.fixture()
        record=v._resolve_successor_references(data)["boundary"][0]["definition_successor"]
        with self.assertRaisesRegex(v.VerificationFailure,"missing guard marker"):
            v._verify_successor(root,record,lambda text:v._required_markers(text,("missing_old_guard",),"original"),row["path"])


class FiniteQualifiedAndTupleTests(unittest.TestCase):
    def call(self, code, *, declaration=None, timeout=False, shadow=False):
        if not timeout:
            return NominalReceiverTests.check_call(self, code, declaration=declaration)
        raw = {
            "x/src/lib.rs": "pub mod a;pub mod b;pub mod other;" + ("pub mod tokio{pub mod time{pub fn timeout(){}}}" if shadow else ""),
            "x/src/a.rs": declaration or "pub struct Owner;impl Owner{pub async fn pair()->Result<(Self,u8),()>{todo!()}pub fn mutate(&self){}}",
            "x/src/other.rs": "pub struct Other;impl Other{pub fn mutate(&self){}}",
            "x/src/b.rs": code,
        }
        lexical = {p:v._strip_rust_non_code(c) for p,c in raw.items()}
        source = {p:v._strip_cfg_test_items(c) for p,c in lexical.items()}
        model = n.NominalIndex(source, raw, {"x":"x"}, all_sources=lexical, dependencies={"x":{"tokio":{"tokio"}}})
        fields = h.nominal_authority_fields(model, "Owner", ("x/src/a.rs",))
        return h.has_authority_call(source["x/src/b.rs"], "Owner", "mutate", fields, source_path="x/src/b.rs")

    def test_angle_inherent_calls_and_function_items(self):
        for body in ["<Owner>::mutate(x);", "let action=<Owner>::mutate;", "Owner::mutate(x);"]:
            with self.subTest(body=body):
                self.assertTrue(self.call("use crate::a::Owner;fn f(x:&Owner){" + body + "}"))
        self.assertFalse(self.call("use crate::a::Owner;fn f(x:&Owner){<crate::other::Other>::mutate(x);}"))

    def test_tuple_for_and_closure_shadow_refuse(self):
        for body in ["for(x,_)in items{x.mutate();}", "for (x, _) in items { x.mutate(); }", "call(|(x,_):(crate::other::Other,u8)|{x.mutate();});"]:
            with self.subTest(body=body), self.assertRaises(h.UnresolvedTypedReceiver):
                self.call("use crate::a::Owner;fn f(x:&Owner,items:Vec<(crate::other::Other,u8)>){" + body + "}")

    def test_closed_tuple_patterns_preserve_outer_binding(self):
        for body in ["for(x,_)in items{}x.mutate();", "let callback=|(x,_):(crate::other::Other,u8)|{};x.mutate();"]:
            with self.subTest(body=body):
                self.assertTrue(self.call("use crate::a::Owner;fn f(x:&Owner,items:Vec<(crate::other::Other,u8)>){" + body + "}"))

    def test_explicit_tuple_constructor_types(self):
        declaration = "pub struct Owner;impl Owner{pub fn pair()->Result<(Self,u8),()>{todo!()}pub fn mutate(&self){}}"
        self.assertTrue(self.call("use crate::a::Owner;fn f(){let(x,_)=Owner::pair()?;x.mutate();}", declaration=declaration))
        other = declaration.replace("(Self,u8)", "(crate::other::Other,u8)")
        self.assertFalse(self.call("use crate::a::Owner;fn f(owner:&Owner){let(x,_)=Owner::pair()?;x.mutate();}", declaration=other))

    def test_timeout_tuple_preserves_owner_and_both_results(self):
        self.assertTrue(self.call("use crate::a::Owner;async fn f(){let(x,_)=tokio::time::timeout(budget(),Owner::pair()).await.map_err(|_|())??;x.mutate();}", timeout=True))
        self.assertTrue(self.call("use crate::a::Owner;use tokio::time::timeout as bounded;async fn f(){let(x,_)=bounded(budget(),Owner::pair()).await??;x.mutate();}", timeout=True))
        other = "pub struct Owner;impl Owner{pub async fn pair()->Result<(crate::other::Other,u8),()>{todo!()}pub fn mutate(&self){}}"
        self.assertFalse(self.call("use crate::a::Owner;async fn f(owner:&Owner){let(x,_)=tokio::time::timeout(budget(),Owner::pair()).await??;x.mutate();}", declaration=other, timeout=True))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.call("use crate::a::Owner;async fn f(){let(x,_)=tokio::time::timeout(budget(),Owner::pair()).await?;x.mutate();}", timeout=True)

    def test_timeout_requires_exact_dependency_identity(self):
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.call("use crate::a::Owner;use crate::tokio;async fn f(){let(x,_)=tokio::time::timeout(budget(),Owner::pair()).await??;x.mutate();}", timeout=True, shadow=True)

    def test_timeout_unknown_future_refuses(self):
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.call("use crate::a::Owner;async fn f(x:&Owner){let(x,_)=tokio::time::timeout(budget(),opaque()).await??;x.mutate();}", timeout=True)

    def test_tuple_unknown_component_refuses(self):
        with self.assertRaises(h.UnresolvedTypedReceiver):
            self.call("use crate::a::Owner;fn f(x:&Owner){let(x,_)=opaque();x.mutate();}")


    def test_tuple_initializer_uses_one_prebinding_environment(self):
        for second, expected in [("Self",True),("crate::other::Other",False)]:
            with self.subTest(second=second):
                other_second = "Self" if expected else "crate::a::Owner"
                raw = {
                    "x/src/lib.rs":"pub mod a;pub mod b;pub mod other;",
                    "x/src/a.rs":"pub struct Owner;impl Owner{pub fn pair(&self)->Result<(crate::other::Other,"+second+"),()>{todo!()}pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other;impl Other{pub fn pair(&self)->Result<(Self,"+other_second+"),()>{todo!()}pub fn mutate(&self){}}",
                    "x/src/b.rs":"use crate::a::Owner;fn f(x:&Owner){let(x,y)=x.pair()?;y.mutate();}",
                }
                lexical = {p:v._strip_rust_non_code(c)for p,c in raw.items()}
                source = {p:v._strip_cfg_test_items(c)for p,c in lexical.items()}
                model=n.NominalIndex(source,raw,{"x":"x"},all_sources=lexical)
                fields=h.nominal_authority_fields(model,"Owner",("x/src/a.rs",))
                self.assertEqual(h.has_authority_call(source["x/src/b.rs"],"Owner","mutate",fields,source_path="x/src/b.rs"),expected)


    def test_exact_standard_arc_new_retains_only_proved_inner_type(self):
        cases = [
            ("std::sync::Arc","Self","Owner::open().await?",True),
            ("std::sync::Arc","crate::other::Other","Owner::open().await?",False),
            ("crate::shadow::Arc","Self","Owner::open().await?",False),
            ("std::sync::Arc","Self","opaque()",None),
        ]
        for arc, result, initializer, expected in cases:
            with self.subTest(arc=arc,result=result,initializer=initializer):
                raw={
                    "x/src/lib.rs":"pub mod a;pub mod b;pub mod other;pub mod shadow;",
                    "x/src/a.rs":"pub struct Owner;impl Owner{pub async fn open()->Result<"+result+",()>{todo!()}pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
                    "x/src/shadow.rs":"pub struct Arc;impl Arc{pub fn new(x:crate::a::Owner)->crate::other::Other{todo!()}}",
                    "x/src/b.rs":"use crate::a::Owner;use "+arc+";async fn f(owner:&Owner){let x=Arc::new("+initializer+");x.mutate();}",
                }
                lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
                source={p:v._strip_cfg_test_items(c)for p,c in lexical.items()}
                model=n.NominalIndex(source,raw,{"x":"x"},all_sources=lexical)
                fields=h.nominal_authority_fields(model,"Owner",("x/src/a.rs",))
                if expected is None:
                    with self.assertRaises(h.UnresolvedTypedReceiver):
                        h.has_authority_call(source["x/src/b.rs"],"Owner","mutate",fields,source_path="x/src/b.rs")
                else:
                    self.assertEqual(h.has_authority_call(source["x/src/b.rs"],"Owner","mutate",fields,source_path="x/src/b.rs"),expected)


    def test_unknown_local_std_path_cannot_borrow_global_arc_identity(self):
        raw={
            "x/src/lib.rs":"pub mod a;pub mod b;pub mod other;pub mod std{pub mod sync{}}",
            "x/src/a.rs":"pub struct Owner;impl Owner{pub async fn open()->Result<Self,()>{todo!()}pub fn mutate(&self){}}",
            "x/src/other.rs":"use std::sync::Arc;use crate::a::Owner;fn known(owner:Owner){let value=Arc::new(owner);}",
            "x/src/b.rs":"use crate::std;use crate::a::Owner;async fn f(owner:&Owner){let x=std::sync::Arc::new(Owner::open().await?);x.mutate();}",
        }
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        source={p:v._strip_cfg_test_items(c)for p,c in lexical.items()}
        model=n.NominalIndex(source,raw,{"x":"x"},all_sources=lexical)
        fields=h.nominal_authority_fields(model,"Owner",("x/src/a.rs",))
        self.assertIn("@external:std::sync::Arc",fields.foreign_types.values())
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(source["x/src/b.rs"],"Owner","mutate",fields,source_path="x/src/b.rs")


    def test_explicit_fnonce_tuple_result_uses_local_constructor_and_input_type(self):
        for returned, expected in [("Self", True), ("crate::other::Other", False)]:
            with self.subTest(returned=returned):
                raw={
                    "x/src/lib.rs":"pub mod a;pub mod b;pub mod route;pub mod other;",
                    "x/src/a.rs":"pub struct Owner;impl Owner{pub fn open()->Result<"+returned+",()>{todo!()}pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
                    "x/src/route.rs":"pub struct Data{pub mode:crate::other::Other}pub struct Route;impl Route{pub fn apply<T>(&self, action:impl FnOnce(&Data)->Result<T,()>)->Result<T,()>{todo!()}}",
                    "x/src/b.rs":"use crate::a::Owner;use crate::route::Route;fn f(route:&Route){let(x,mode)=route.apply(|fixed|{let x=Owner::open()?;Ok((x,fixed.mode))})?;x.mutate();}",
                }
                lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
                source={p:v._strip_cfg_test_items(c)for p,c in lexical.items()}
                model=n.NominalIndex(source,raw,{"x":"x"},all_sources=lexical)
                fields=h.nominal_authority_fields(model,"Owner",("x/src/a.rs",))
                self.assertEqual(h.has_authority_call(source["x/src/b.rs"],"Owner","mutate",fields,source_path="x/src/b.rs"),expected)

    def test_callback_tuple_does_not_infer_unproved_returns_or_shadowed_ok(self):
        cases=[
            ("let x=Owner::open()?;Ok((x,fixed.mode))", "fn Ok(x:(Owner,Other))->Result<(Other,Other),()>{todo!()}", ""),
            ("let x=Owner::open()?;Ok((x,fixed.mode))", "", "use crate::bad::*;"),
            ("if opaque(){return Ok((Owner::open()?,fixed.mode));}let x=Owner::open()?;Ok((x,fixed.mode))", "", ""),
            ("let x=opaque();Ok((x,fixed.mode))", "", ""),
        ]
        for body, declaration, imports in cases:
            with self.subTest(body=body,declaration=declaration,imports=imports):
                raw={
                    "x/src/lib.rs":"pub mod a;pub mod b;pub mod route;pub mod other;pub mod bad;",
                    "x/src/a.rs":"pub struct Owner;impl Owner{pub fn open()->Result<Self,()>{todo!()}pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
                    "x/src/bad.rs":"pub fn Ok(x:(crate::a::Owner,crate::other::Other))->Result<(crate::other::Other,crate::other::Other),()>{todo!()}",
                    "x/src/route.rs":"pub struct Data{pub mode:crate::other::Other}pub struct Route;impl Route{pub fn apply<T>(&self, action:impl FnOnce(&Data)->Result<T,()>)->Result<T,()>{todo!()}}",
                    "x/src/b.rs":"use crate::a::Owner;use crate::other::Other;use crate::route::Route;"+imports+declaration+"fn f(route:&Route){let(x,mode)=route.apply(|fixed|{"+body+"})?;x.mutate();}",
                }
                lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
                source={p:v._strip_cfg_test_items(c)for p,c in lexical.items()}
                model=n.NominalIndex(source,raw,{"x":"x"},all_sources=lexical)
                fields=h.nominal_authority_fields(model,"Owner",("x/src/a.rs",))
                with self.assertRaises(h.UnresolvedTypedReceiver):
                    h.has_authority_call(source["x/src/b.rs"],"Owner","mutate",fields,source_path="x/src/b.rs")


class FiniteAggregateReceiverTests(unittest.TestCase):
    def fields(self, raw, target="Owner"):
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        sources={p:v._strip_cfg_test_items(c)for p,c in lexical.items()}
        model=n.NominalIndex(sources,raw,{"x":"x"},all_sources=lexical)
        fields=h.nominal_authority_fields(model,target,("x/src/owner.rs",))
        return sources,fields

    def test_direct_struct_literal_preserves_exact_nominal_owner(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                raw={
                    "x/src/lib.rs":"mod owner;mod other;mod caller;",
                    "x/src/owner.rs":"pub struct Owner{pub value:u8}impl Owner{pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other{pub value:u8}impl Other{pub fn mutate(&self){}}",
                    "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;fn f(){"+selected+"{value:0}.mutate();}",
                }
                sources,fields=self.fields(raw)
                self.assertEqual(h.has_authority_call(sources["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)
        raw["x/src/caller.rs"]="use crate::owner::Owner;fn f(){Opaque{value:0}.mutate();}"
        sources,fields=self.fields(raw)
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(sources["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")

    def test_enum_payloads_preserve_arm_type_and_later_tuple_binding(self):
        raw={
            "x/src/lib.rs":"mod owner;mod other;mod launch;",
            "x/src/owner.rs":"pub struct Owner;pub struct Config;impl Owner{pub fn mutate(&self){}pub async fn prepare(self,c:Config)->Result<(Self,Config),()>{todo!()}pub async fn complete(self,c:Config)->Result<(Self,Config),()>{todo!()}}",
            "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
            "x/src/launch.rs":"use crate::owner::{Owner,Config};use crate::other::Other;pub enum Launch{Current(Box<Other>),Original(Box<Owner>)}impl Launch{async fn run(self,c:Config){match self{Self::Current(x)=>x.mutate(),Self::Original(x)=>{let(x,c)=x.prepare(c).await?;let(x,c)=Owner::complete(x,c).await?;x.mutate();}}}}",
        }
        sources,fields=self.fields(raw)
        self.assertTrue(h.has_authority_call(sources["x/src/launch.rs"],"Owner","mutate",fields,source_path="x/src/launch.rs"))
        for body in [
            "match self{Self::Current(x)=>x.mutate(),Self::Original(_)=>{}}",
            "match self{Self::Original(x)=>{let x:Other=todo!();x.mutate();}Self::Current(_)=>{}}",
        ]:
            with self.subTest(body=body):
                raw["x/src/launch.rs"]="use crate::owner::{Owner,Config};use crate::other::Other;pub enum Launch{Current(Box<Other>),Original(Box<Owner>)}impl Launch{async fn run(self,c:Config){"+body+"}}"
                sources,fields=self.fields(raw)
                self.assertFalse(h.has_authority_call(sources["x/src/launch.rs"],"Owner","mutate",fields,source_path="x/src/launch.rs"))

    def test_enum_unknown_payload_or_wrong_nominal_cannot_inherit_outer_owner(self):
        for declaration,pattern in [
            ("pub enum Launch{Current(Opaque)}","Self::Current(x)"),
            ("pub enum Launch{Current((Owner,Other))}","Self::Current((x,_))"),
            ("pub enum Launch{Current(Owner)}pub enum OtherLaunch{Current(Owner)}","OtherLaunch::Current(x)"),
        ]:
            with self.subTest(declaration=declaration,pattern=pattern):
                raw={
                    "x/src/lib.rs":"mod owner;mod other;mod launch;",
                    "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other;",
                    "x/src/launch.rs":"use crate::owner::Owner;use crate::other::Other;"+declaration+"impl Launch{fn f(self,x:&Owner){match self{"+pattern+"=>x.mutate()}}}",
                }
                sources,fields=self.fields(raw)
                with self.assertRaises(h.UnresolvedTypedReceiver):
                    h.has_authority_call(sources["x/src/launch.rs"],"Owner","mutate",fields,source_path="x/src/launch.rs")

    def test_bounded_cache_preserves_hits_eviction_and_fresh_source(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        with TemporaryDirectory()as directory:
            root=Path(directory);src=root/"src";src.mkdir()
            count=v._MAX_CACHED_AUTHORITY_VIEWS+1
            names=["Owner"+str(i)for i in range(count)]
            (src/"lib.rs").write_text("mod owner;mod caller;")
            sequence=[0,0]+list(range(1,count))+[0]
            methods="".join("pub fn run_"+str(i)+"(&self){}"for i in range(len(sequence)))
            (src/"owner.rs").write_text("".join("pub struct "+name+";impl "+name+"{"+methods+"}"for name in names)+"pub struct Unrelated;impl Unrelated{"+methods+"}")
            caller="use crate::owner::{"+",".join(names+["Unrelated"])+"};fn call("+",".join("v"+str(i)+":&"+name for i,name in enumerate(names))+"){"+ "".join("v"+str(i)+".run_"+str(j)+"();"for j,i in enumerate(sequence))+"}"
            (src/"caller.rs").write_text(caller)
            manifest='schema_version=2\ntyped_nominal=true\nplan_id="HEPTA-GLOBAL-MODULAR-DEVELOPMENT-PLAN"\nsource_roots=["src"]\nignored_path_fragments=["/tests/"]\n[authority]\nproduction=false\n[privileged_inventory]\nrequired_boundary_ids='+str(["b"+str(i)for i in range(len(sequence))]).replace("'",'"')+'\n'
            for ordinal,index in enumerate(sequence):
                name=names[index]
                manifest+='[[boundary]]\nid="b'+str(ordinal)+'"\nsymbol="'+name+'::run_'+str(ordinal)+'"\nreceiver_type="'+name+'"\ndefinition_path="src/owner.rs"\ndefinition_markers=["pub struct '+name+';"]\nproduct_callers=["src/caller.rs"]\ncaller_markers=["fn call("]\n'
            manifest+='[[protected_file]]\npath="src/owner.rs"\nrequired=["pub struct Owner0;"]\nforbidden=["unsafe"]\n'
            (root/"CALLERS.toml").write_text(manifest)
            sizes=[];remember=v._remember_authority_fields
            def record(cache,key,value):
                remember(cache,key,value);sizes.append(len(cache))
            with patch.object(v,"_remember_authority_fields",side_effect=record),patch.object(h,"nominal_authority_fields",wraps=h.nominal_authority_fields)as built:
                cached=v.verify(root)
            self.assertEqual(built.call_count,count+1)
            self.assertTrue(sizes and max(sizes)<=v._MAX_CACHED_AUTHORITY_VIEWS)
            def uncached():
                data=v._load_manifest(root/"CALLERS.toml")
                sources={p.relative_to(root).as_posix():v._strip_cfg_test_items(v._strip_rust_non_code(p.read_text()))for p in v._source_files(root,("src",))}
                model=v._build_nominal_index(root,sources)
                return [v._verify_boundary(root,b,sources,("/tests/",),nominal_index=model)for b in v._boundary_rows(data)]
            self.assertEqual(cached["boundaries"],uncached())
            (src/"caller.rs").write_text(caller.replace("v0:&Owner0","v0:&Unrelated"))
            for scan in [lambda:v.verify(root),uncached]:
                with self.assertRaisesRegex(v.VerificationFailure,"caller set mismatch"):
                    scan()
        v._self_test_typed_field_cache()


class FiniteEnumShadowAndModeTests(unittest.TestCase):
    fields=FiniteAggregateReceiverTests.fields

    def test_imported_or_blocklike_enum_arm_never_inherits_outer_binding(self):
        samples=[
            "use self::Launch::Original;impl Launch{fn f(self,x:&Other){match self{Original(x)=>x.mutate(),_=>{}}}}",
            "impl Launch{fn f(self,x:&Other,flag:bool){match self{Self::Original(x)=>if flag{x.mutate();} Self::Current(_)=>{}}}}",
            "use self::Launch::Current;impl Launch{fn f(self,x:&Owner){match self{Current(x)=>x.mutate(),_=>{}}}}",
            "impl Launch{fn f(self,x:&Owner,flag:bool){match self{Self::Current(x)=>if flag{x.mutate();} Self::Original(_)=>{}}}}",
        ]
        for body in samples:
            with self.subTest(body=body):
                raw={
                    "x/src/lib.rs":"mod owner;mod other;mod launch;",
                    "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
                    "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
                    "x/src/launch.rs":"use crate::owner::Owner;use crate::other::Other;pub enum Launch{Current(Box<Other>),Original(Box<Owner>)}"+body,
                }
                sources,fields=self.fields(raw)
                with self.assertRaises(h.UnresolvedTypedReceiver):
                    h.has_authority_call(sources["x/src/launch.rs"],"Owner","mutate",fields,source_path="x/src/launch.rs")

    def test_unix_mode_preserves_proved_std_owner_and_refuses_unproved_trait(self):
        for imported,expected in [
            ("use std::os::unix::fs::OpenOptionsExt;",False),
            ("",None),
            ("use std::os::windows::fs::OpenOptionsExt;",None),
        ]:
            with self.subTest(imported=imported):
                raw={
                    "x/src/lib.rs":"mod owner;mod caller;",
                    "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
                    "x/src/caller.rs":"use crate::owner::Owner;"+imported+'fn f(){std::fs::OpenOptions::new().write(true).create_new(true).mode(0o600).open("x");}',
                }
                sources,fields=self.fields(raw)
                if expected is None:
                    with self.assertRaises(h.UnresolvedTypedReceiver):
                        h.has_authority_call(sources["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
                else:
                    self.assertEqual(h.has_authority_call(sources["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)
        raw={
            "x/src/lib.rs":"mod owner;mod caller;mod std{pub mod fs{pub struct OpenOptions;impl OpenOptions{pub fn new()->Self{todo!()}pub fn mode(self,_:u32)->crate::owner::Owner{todo!()}}}}",
            "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
            "x/src/caller.rs":"use crate::owner::Owner;fn f(){crate::std::fs::OpenOptions::new().mode(0o600).open();}",
        }
        sources,fields=self.fields(raw)
        self.assertTrue(h.has_authority_call(sources["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"))



class FiniteDeclaredPatternCallbackTests(unittest.TestCase):
    fields=FiniteAggregateReceiverTests.fields

    def check(self, body, expected, extra=""):
        raw={
            "x/src/lib.rs":"mod owner;mod other;mod caller;",
            "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
            "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
            "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+extra+body,
        }
        sources,fields=self.fields(raw)
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(sources["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(sources["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_tuple_match_preserves_slot_and_simultaneous_shadow(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(first:u8,value:"+selected+",x:&Owner){match(first,value){(_,x)=>{x.mutate();}}}",expected)
        self.check("fn f(x:Owner,y:Other){match(x,y){(y,x)=>{x.mutate();}}}",False)

    def test_tuple_struct_enum_and_named_field_share_exact_initializer(self):
        extra="struct Inner{value:Other}enum Launch{Only(Box<Inner>)}struct Startup(Launch);"
        self.check("impl Startup{fn f(self,value:&Owner){match self.0{Launch::Only(root)=>{let Inner{value}=*root;value.mutate();}}}}",False,extra)
        self.check("impl Startup{fn f(self,value:&Owner){match self.0{Launch::Only(root)=>{let Wrong{value}=*root;value.mutate();}}}}",None,extra)
        self.check("fn f(value:&Other,source:Option<(Owner,u8)>){if let Some((value,_))=source{value.mutate();}}",True)

    def test_associated_fnonce_argument_contract_preserves_wrappers(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                extra="struct Adapter;impl Adapter{fn inspect(&self,a:u8,action:impl FnOnce(Option<&"+selected+">)->Result<(),()>)->Result<(),()>{todo!()}}"
                self.check("fn f(adapter:&Adapter,x:&Owner){Adapter::inspect(adapter,0,|x|{let x=x.ok_or_else(||())?;x.mutate();Ok(())});}",expected,extra)
        extra="struct Adapter;impl Adapter{fn inspect(&self,a:impl FnMut(Option<&Other>)->Result<(),()>)->Result<(),()>{todo!()}}"
        self.check("fn f(adapter:&Adapter,x:&Owner){Adapter::inspect(adapter,|x|{let x=x.ok_or_else(||())?;x.mutate();Ok(())});}",None,extra)


class FiniteScopedFactoryTests(unittest.TestCase):
    fields=FiniteAggregateReceiverTests.fields

    def check(self,raw,expected,method="mutate"):
        sources,fields=self.fields(raw)
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(sources["x/src/caller.rs"],"Owner",method,fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(sources["x/src/caller.rs"],"Owner",method,fields,source_path="x/src/caller.rs"),expected)

    def test_qualified_free_factory_uses_actual_module_return(self):
        raw={"x/src/lib.rs":"mod owner;mod other;mod left;mod right;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/left.rs":"pub fn make()->Result<crate::owner::Owner,()>{todo!()}",
             "x/src/right.rs":"pub fn make()->Result<crate::other::Other,()>{todo!()}"}
        for route,expected in [("crate::left",True),("crate::right",False),("crate::missing",None)]:
            with self.subTest(route=route):
                raw["x/src/caller.rs"]="use crate::owner::Owner;fn f(){let x="+route+"::make()?;x.mutate();}"
                self.check(raw,expected)
        raw["x/src/caller.rs"]="fn f(){let x=crate::left::make()?;x.mutate();}"
        self.check(raw,True)
        raw["x/src/caller.rs"]="use crate::owner::Owner;use crate::left as selected;fn f(){let x=selected::make()?;x.mutate();}"
        self.check(raw,True)

    def test_private_tuple_alias_uses_method_definition_scope(self):
        raw={"x/src/lib.rs":"mod owner;mod other;mod adapter;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/adapter.rs":"use crate::owner::Owner;use crate::other::Other;type Pair=(Owner,Other);pub struct Adapter;impl Adapter{pub fn take(&mut self)->Result<Option<Pair>,()>{todo!()}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;use crate::adapter::Adapter;type Pair=(Other,Owner);fn f(a:&mut Adapter){let x=a.take()?;if let Some((value,_))=x{value.mutate();}}"}
        self.check(raw,True)
        raw["x/src/adapter.rs"]=raw["x/src/adapter.rs"].replace("type Pair=(Owner,Other)","type Pair=(Other,Owner)")
        self.check(raw,False)
        raw["x/src/adapter.rs"]=raw["x/src/adapter.rs"].replace("type Pair=(Other,Owner)","type Pair=(Opaque,Owner)")
        self.check(raw,None)

    def test_external_formatter_and_serializer_do_not_name_authority(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn finish(&self){}}",
             "x/src/caller.rs":'use crate::owner::Owner;fn f(formatter:&mut std::fmt::Formatter){formatter.debug_struct("X").field("x",&0).finish();}'}
        self.check(raw,False,"finish")
        raw["x/src/caller.rs"]="use crate::owner::Owner;fn f(){let x=form_urlencoded::Serializer::new(String::new());x.finish();}"
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"form_urlencoded":{"form_urlencoded"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        self.assertFalse(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"))
        raw["x/src/lib.rs"]+="mod std{pub mod fmt{pub struct Formatter;impl Formatter{pub fn debug_struct(&self,x:&str)->crate::owner::Owner{todo!()}}}}"
        raw["x/src/caller.rs"]='use crate::owner::Owner;fn f(formatter:&mut crate::std::fmt::Formatter){formatter.debug_struct("X").finish();}'
        self.check(raw,True,"finish")
        raw["x/src/caller.rs"]='use crate::owner::Owner;fn f(formatter:&mut Opaque){formatter.debug_struct("X").finish();}'
        self.check(raw,None,"finish")


class FiniteDereferenceOriginTests(unittest.TestCase):
    fields=FiniteAggregateReceiverTests.fields
    def check(self,body,expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"#[derive(Clone,Copy)]pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"#[derive(Clone,Copy)]pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+body}
        sources,fields=self.fields(raw)
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(sources["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(sources["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_custom_deref_is_unknown_and_standard_pointer_is_proved(self):
        self.check("struct Wrapper(Owner);impl std::ops::Deref for Wrapper{type Target=Owner;fn deref(&self)->&Owner{&self.0}}fn f(w:Wrapper){let x=*w;x.mutate();}",None)
        for annotation,expected in [("Box<Owner>",True),("&Owner",True),("Box<Other>",False),("Wrapper",None)]:
            with self.subTest(annotation=annotation):
                self.check("fn f(w:"+annotation+"){let x=*w;x.mutate();}",expected)
        self.check("struct Wrapper;impl std::ops::Deref for Wrapper{type Target=Other;fn deref(&self)->&Other{todo!()}}fn f(w:&Owner){let w:Wrapper=todo!();let x=*w;x.mutate();}",None)


class FiniteOptionBlockAndTokioTests(unittest.TestCase):
    fields=FiniteAggregateReceiverTests.fields

    def check(self,body,expected,extra="",dependencies=None):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+extra+body}
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies=dependencies)
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_option_map_transpose_and_declared_and_then_return(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                extra="struct Factory;impl Factory{fn bind(n:u8)->Result<"+selected+",()>{todo!()}fn take(&mut self)->Option<"+selected+">{todo!()}}"
                self.check("fn f(source:Option<u8>){let result=source.map(|n|{Factory::bind(n)}).transpose()?;if let Some(x)=result{x.mutate();}}",expected,extra)
                self.check("fn f(source:Option<&mut Factory>){let result=source.and_then(Factory::take);if let Some(x)=result{x.mutate();}}",expected,extra)

    def test_match_return_joins_only_equal_nominal_components(self):
        self.check("fn f(flag:bool,owner:Owner,other:Other){let(x,_)=match flag{true=>(owner,opaque()),false=>(owner,opaque())};x.mutate();}",True,"fn opaque()->u8{0}")
        self.check("fn f(flag:bool,owner:Owner,other:Other){let(x,_)=match flag{true=>(owner,0),false=>(other,0)};x.mutate();}",None)
        self.check("fn f(source:Option<Owner>){let result=match source{Some(x)=>{Some(x)},None=>None};if let Some(x)=result{x.mutate();}}",True)
        self.check("fn f(source:Option<Other>,x:&Owner){let result=match source{Some(x)=>{Some(x)},None=>None};if let Some(x)=result{x.mutate();}}",False)

    def test_tokio_blocking_join_preserves_one_success_tuple(self):
        deps={"x":{"tokio":{"tokio"}}}
        for selected,expected in [("context",True),("other",False)]:
            with self.subTest(selected=selected):
                self.check("async fn f(context:Owner,other:Other){let(context,_)=tokio::task::spawn_blocking(move||{Ok::<_,()>(("+selected+",opaque()))}).await.map_err(|e|e)??;context.mutate();}",expected,"fn opaque()->u8{0}",deps)
        self.check("async fn f(context:Owner,flag:bool){let(context,_)=tokio::task::spawn_blocking(move||{if flag{return Ok::<_,()>((context,0));}Ok::<_,()>((context,1))}).await.map_err(|e|e)??;context.mutate();}",None,dependencies=deps)
        self.check("async fn f(context:Owner){let(context,_)=tokio::task::spawn_blocking(move||{Ok((context,0))}).await.map_err(|e|e)??;context.mutate();}",None,"fn Ok<T>(x:T)->Result<T,()>{std::result::Result::Ok(x)}",deps)

    def test_local_tokio_and_local_none_cannot_impersonate_standard_contracts(self):
        deps={"x":{"tokio":{"tokio"}}}
        extra="mod tokio{pub mod task{pub fn spawn_blocking<F>(f:F)->std::future::Ready<Result<Result<(crate::other::Other,u8),()>,()>>{todo!()}}}"
        self.check("async fn f(context:Owner){let(context,_)=tokio::task::spawn_blocking(move||{Ok::<_,()>((context,0))}).await.map_err(|e|e)??;context.mutate();}",None,extra,deps)
        self.check("fn f(source:Option<Other>,x:Owner){let result=match source{Some(v)=>Some(v),None=>None};if let Some(x)=result{x.mutate();}}",None,"const None:Option<Owner>=Some(Owner);")

    def test_callback_slot_counts_struct_literal_as_one_argument(self):
        extra="struct Config{a:u8,b:u8}struct Adapter;impl Adapter{fn inspect(&self,config:Config,action:impl FnOnce(Option<&Owner>)->Result<(),()>)->Result<(),()>{todo!()}}"
        self.check("fn f(adapter:&Adapter){Adapter::inspect(adapter,Config{a:0,b:0},|x|{let x=x.ok_or_else(||())?;x.mutate();Ok(())});}",True,extra)


class FiniteSyntheticOriginScopeTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check
    fields=FiniteAggregateReceiverTests.fields

    def test_function_local_tokio_is_not_external_inside_match_blocks(self):
        body="async fn f(flag:bool,o:Other)->Result<(),()>{mod tokio{pub mod task{pub async fn spawn_blocking<F>(_:F)->Result<Result<crate::owner::Owner,()>,()>{Ok(Ok(crate::owner::Owner))}}}let x=match flag{true=>{tokio::task::spawn_blocking(move||Ok::<Other,()>(o)).await??},false=>{tokio::task::spawn_blocking(move||Ok::<Other,()>(o)).await??}};x.mutate();Ok(())}"
        self.check(body,None,dependencies={"x":{"tokio":{"tokio"}}})
        self.check("async fn f(flag:bool,o:Owner)->Result<(),()>{let x=match flag{true=>{tokio::task::spawn_blocking(move||Ok::<Owner,()>(o)).await??},false=>{tokio::task::spawn_blocking(move||Ok::<Owner,()>(o)).await??}};x.mutate();Ok(())}",True,dependencies={"x":{"tokio":{"tokio"}}})

    def test_function_local_module_factory_does_not_use_outer_signature(self):
        for local in [
            "mod factory{pub fn build()->crate::owner::Owner{crate::owner::Owner}}",
            "use crate::local_factory as factory;",
        ]:
            raw={"x/src/lib.rs":"mod owner;mod other;mod factory;mod local_factory;mod caller;",
                 "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
                 "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
                 "x/src/factory.rs":"pub fn build()->crate::other::Other{crate::other::Other}",
                 "x/src/local_factory.rs":"pub fn build()->crate::owner::Owner{crate::owner::Owner}",
                 "x/src/caller.rs":"use crate::factory;fn f(flag:bool){"+local+"let x=match flag{true=>{factory::build()},false=>{factory::build()}};x.mutate();}"}
            lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
            model=n.NominalIndex(lexical,raw,{"x":"x"})
            fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
            with self.subTest(local=local),self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")


class FiniteDeclaredConstructorTests(unittest.TestCase):
    def check(self, owner, other, caller, expected, root="mod owner;mod other;mod caller;"):
        raw={"x/src/lib.rs":root,"x/src/owner.rs":owner,
             "x/src/other.rs":other,"x/src/caller.rs":caller}
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_tuple_struct_constructor_uses_its_declared_nominal_type(self):
        owner="pub struct Owner<'a>(pub &'a [u8]);impl Owner<'_>{pub fn mutate(&self){}}"
        other="pub struct Other<'a>(pub &'a [u8]);impl Other<'_>{pub fn mutate(&self){}}"
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check(owner,other,"use crate::owner::Owner;use crate::other::Other;fn f(bytes:&[u8]){let x="+selected+"(bytes);x.mutate();}",expected)

    def test_tuple_constructor_does_not_certify_a_shadowing_value(self):
        owner="pub struct Owner(pub u8);impl Owner{pub fn mutate(&self){}}"
        other="pub struct Other;impl Other{pub fn mutate(&self){}}"
        self.check(owner,other,"use crate::owner::Owner;fn f(){fn Owner(_:u8)->crate::other::Other{crate::other::Other}let x=Owner(0);x.mutate();}",None)

    def test_builtin_default_derive_and_inherent_method_are_distinct(self):
        owner="#[derive(Default)]pub struct Owner;impl Owner{pub fn mutate(&self){}}"
        other="#[derive(Default)]pub struct Other;impl Other{pub fn mutate(&self){}}"
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check(owner,other,"use crate::owner::Owner;use crate::other::Other;fn f(){let x="+selected+"::default();x.mutate();}",expected)
        owner+="#[allow(dead_code)]impl Owner{pub fn default()->crate::other::Other{crate::other::Other}}"
        self.check(owner,other,"use crate::owner::Owner;fn f(){let x=Owner::default();x.mutate();}",False)

    def test_unproved_default_macro_origin_stays_unresolved(self):
        owner="#[derive(Default)]pub struct Owner;impl Owner{pub fn mutate(&self){}}"
        other="pub struct Other;impl Other{pub fn mutate(&self){}}"
        self.check(owner,other,"use crate::owner::Owner;fn f(){let x=Owner::default();x.mutate();}",None,
                   "#[macro_use]extern crate custom_derives;mod owner;mod other;mod caller;")

    def test_windows_open_options_share_mode_requires_the_standard_trait(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":"use std::fs::OpenOptions;use std::os::windows::fs::OpenOptionsExt;fn f(){let mut x=OpenOptions::new();x.read(true).share_mode(0).open(\"path\");}"}
        for standard in [True,False]:
            sample=dict(raw)
            if not standard:
                sample["x/src/caller.rs"]=sample["x/src/caller.rs"].replace("use std::os::windows::fs::OpenOptionsExt;","trait OpenOptionsExt{fn share_mode(&self,n:u32)->crate::owner::Owner;}impl OpenOptionsExt for std::fs::OpenOptions{fn share_mode(&self,n:u32)->crate::owner::Owner{crate::owner::Owner}}")
            lexical={p:v._strip_rust_non_code(c)for p,c in sample.items()}
            model=n.NominalIndex(lexical,sample,{"x":"x"})
            fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
            with self.subTest(standard=standard):
                if standard:self.assertFalse(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"))
                else:self.assertTrue(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"))


class FiniteDeclaredReturnAndPatternTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_same_named_some_pattern_uses_the_original_tuple_scrutinee_once(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(flag:bool,model:Option<&"+selected+">){match(flag,model){(true,Some(model))=>model.mutate(),_=>()}}",expected)
                self.check("fn f(model:Option<&"+selected+">){match model{Some(model)=>model.mutate(),None=>()}}",expected)

    def test_local_free_function_return_keeps_its_nominal_result(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(){let x=factory()?;x.mutate();}",expected,"fn factory()->Result<"+selected+",()>{todo!()}")

    def test_local_value_or_item_shadow_does_not_use_module_free_function(self):
        self.check("fn f(){fn factory()->Owner{Owner}let x=factory()?;x.mutate();}",None,
                   "fn factory()->Result<Other,()>{todo!()}")
        self.check("fn f(factory:Opaque){let x=factory();x.mutate();}",None,
                   "fn factory()->Other{Other}")

    def test_explicit_closure_return_type_is_preserved(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(){let decode=|bytes:&[u8]|->Result<"+selected+",()>{todo!()};let x=decode(&[])?;x.mutate();}",expected)

    def test_diverging_error_arm_does_not_hide_a_proved_success_value(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(input:Result<"+selected+",()>)->Result<(),()>{let x=match input{Ok(x)=>x,Err(error)=>{cleanup();return Err(error);}};x.mutate();Ok(())}",expected,"fn cleanup(){}")
        self.check("fn f(input:Result<Owner,()>)->Result<(),()>{let x=match input{Ok(x)=>x,Err(error)=>{return Other;}};x.mutate();Ok(())}",None)

    def test_imported_free_function_route_is_explicit(self):
        raw={"x/src/lib.rs":"mod owner;mod other;mod factory;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/factory.rs":"pub fn make()->Result<crate::owner::Owner,()>{todo!()}",
             "x/src/caller.rs":"use crate::factory::make as factory;fn f(){let x=factory()?;x.mutate();}"}
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        self.assertTrue(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"))


class FiniteStandardContainerTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_vector_and_slice_element_keeps_declared_nominal_identity(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            for shape in ["Vec<"+selected+">","&["+selected+"]","std::vec::Vec<"+selected+">"]:
                with self.subTest(selected=selected,shape=shape):
                    self.check("fn f(items:"+shape+"){for x in items{x.mutate();}}",expected)
        self.check("struct Vec<T>(T);fn f(items:Vec<Other>,x:&Owner){for x in items{x.mutate();}}",None)

    def test_array_zip_preserves_each_complete_nominal_slot(self):
        for slot,expected in [("x",True),("y",False)]:
            with self.subTest(slot=slot):
                self.check("fn f(a:Owner,b:Owner,other:Other){let items=[a,b];for(x,y)in items.iter().zip([&other,&other]){"+slot+".mutate();}}",expected)
        self.check("fn f(a:Owner,b:Other){let items=[a,b];for x in items{x.mutate();}}",None)
        self.check("fn f(items:Opaque,x:&Owner){for(x,_)in items{x.mutate();}}",None)

    def test_last_then_named_enum_field_uses_the_declared_variant(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            extra="enum Observation{Training{candidate:"+selected+",flag:u8},Other}struct Receipt{observation:Observation}struct Store{receipts:Vec<Receipt>}"
            with self.subTest(selected=selected):
                self.check("impl Store{fn f(&self){let receipt=self.receipts.last().ok_or(())?;let Observation::Training{candidate,..}=&receipt.observation else{return;};candidate.mutate();}}",expected,extra)
        self.check("enum Observation{Training{candidate:Owner}}enum Wrong{Training{candidate:Other}}fn f(value:Observation){let Wrong::Training{candidate}=value else{return;};candidate.mutate();}",None)

    def test_standard_mutex_block_tuple_projects_guard_fields(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            extra="use std::sync::{Arc,Mutex};struct State{value:Option<Arc<"+selected+">>}struct Host{state:Mutex<State>}"
            with self.subTest(selected=selected):
                self.check("impl Host{fn f(&self){let(x,ignored)={let state=self.state.try_lock().map_err(|e|e)?;(Arc::clone(state.value.as_ref().ok_or(())?),opaque())};x.mutate();}}",expected,extra+"fn opaque()->u8{0}")

    def test_custom_mutex_does_not_inherit_standard_guard_projection(self):
        extra="struct Mutex<T>(T);struct State{value:Other}struct Host{state:Mutex<State>}"
        self.check("impl Host{fn f(&self,x:&Owner){let x={let state=self.state.try_lock()?;state.value};x.mutate();}}",None,extra)

    def test_unknown_vector_import_is_not_a_standard_collection(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use opaque::*;use crate::owner::Owner;fn f(items:Vec<Owner>){for x in items{x.mutate();}}"}
        lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"opaque":{"opaque"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")


class FiniteNamedPatternAndFnParameterTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_let_else_named_fields_do_not_exist_in_the_else_scope(self):
        extra="enum Observation{Training{candidate:Owner},Missing}"
        self.check("fn f(value:Observation,candidate:Other){let Observation::Training{candidate}=value else{candidate.mutate();return;};}",False,extra)
        self.check("fn f(value:Observation,candidate:Owner){let Observation::Training{candidate}=value else{candidate.mutate();return;};}",True,extra)
        self.check("fn f(value:Observation){let Observation::Training{candidate}=value else{return;};candidate.mutate();}",True,extra)

    def test_fn_method_callback_uses_declared_self_parameter(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            extra="struct Reader;impl Reader{fn list<T>(&mut self,n:usize,read:impl Fn(&mut "+selected+")->Result<T,()>)->Result<Vec<T>,()>{todo!()}}"
            with self.subTest(selected=selected):
                self.check("fn f(reader:&mut Reader){reader.list(3,|r|{r.mutate();Ok(())});}",expected,extra)
        extra="struct Reader;impl Reader{fn list<T>(&mut self,n:usize,read:impl Fn(&mut Self)->Result<T,()>)->Result<Vec<T>,()>{todo!()}fn mutate(&self){}}"
        self.check("fn f(reader:&mut Reader){reader.list(3,|r|{r.mutate();Ok(())});}",False,extra)

    def test_fnmut_callback_contract_remains_outside_the_finite_subset(self):
        extra="struct Reader;impl Reader{fn list<T>(&mut self,read:impl FnMut(&mut Other)->Result<T,()>)->Result<Vec<T>,()>{todo!()}}"
        self.check("fn f(reader:&mut Reader,r:&Owner){reader.list(|r|{r.mutate();Ok(())});}",None,extra)


class FiniteBorrowedFreeReturnBoundaryTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check
    def test_original_borrowed_helper_refusal_and_owned_factory_remain_distinct(self):
        self.check("fn f(owner:&Owner){let unknown=opaque(owner);unknown.mutate();}",None,
                   "fn opaque(owner:&Owner)->&Owner{owner}")
        self.check("fn f(owner:&Owner){let unknown=owned(owner);unknown.mutate();}",True,
                   "fn owned(owner:&Owner)->Owner{Owner}")
        self.check("fn f(other:&Other,owner:&Owner){let unknown=borrowed(other);unknown.mutate();}",None,
                   "fn borrowed(other:&Other)->&Other{other}")


class FiniteInnerPreludeAttributeTests(unittest.TestCase):
    def test_inner_no_implicit_prelude_refuses_bare_vec(self):
        raw={"x/src/lib.rs":"#![no_implicit_prelude]\nmod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;fn f(items:Vec<Owner>){for x in items{x.mutate();}}"}
        for location in ["root","caller"]:
            sample=dict(raw)
            if location=="caller":
                sample["x/src/lib.rs"]=sample["x/src/lib.rs"].replace("#![no_implicit_prelude]\n","")
                sample["x/src/caller.rs"]="#![no_implicit_prelude]\n"+sample["x/src/caller.rs"]
            lexical={p:v._strip_rust_non_code(c)for p,c in sample.items()}
            model=n.NominalIndex(lexical,sample,{"x":"x"})
            fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
            with self.subTest(location=location),self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")

    def test_inner_attribute_does_not_certify_default_or_clone_derives(self):
        for body in ["let x=Owner::default();x.mutate();","let x=owner.clone();x.mutate();"]:
            raw={"x/src/lib.rs":"#![no_implicit_prelude]\nmod owner;mod caller;",
                 "x/src/owner.rs":"#[derive(Default,Clone)]pub struct Owner;impl Owner{pub fn mutate(&self){}}",
                 "x/src/caller.rs":"use crate::owner::Owner;fn f(owner:&Owner){"+body+"}"}
            lexical={p:v._strip_rust_non_code(c)for p,c in raw.items()}
            model=n.NominalIndex(lexical,raw,{"x":"x"})
            fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
            with self.subTest(body=body),self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")


class FiniteLocalStandardSpellingTests(unittest.TestCase):
    def check(self, body, expected, custom=""):
        raw = {
            "x/src/lib.rs": "mod owner;mod other;mod custom;mod caller;",
            "x/src/owner.rs": "pub struct Owner;impl Owner{pub fn mutate(&self){}}",
            "x/src/other.rs": "pub struct Other;impl Other{pub fn mutate(&self){}}",
            "x/src/custom.rs": custom,
            "x/src/caller.rs": "use crate::owner::Owner;use crate::other::Other;"
                "struct Holder{value:Other}struct OwnerHolder{value:Owner}" + body,
        }
        lexical = {p:v._strip_rust_non_code(c) for p,c in raw.items()}
        model = n.NominalIndex(lexical, raw, {"x":"x"})
        fields = h.nominal_authority_fields(model, "Owner", ("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"], "Owner", "mutate",
                                     fields, source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(
                lexical["x/src/caller.rs"], "Owner", "mutate",
                fields, source_path="x/src/caller.rs"), expected)

    def test_standard_mutex_keeps_owner_and_other_fields(self):
        self.check("fn f(x:std::sync::Mutex<OwnerHolder>){let guard=x.lock().unwrap();guard.value.mutate();}", True)
        self.check("fn f(x:std::sync::Mutex<Holder>){let guard=x.lock().unwrap();guard.value.mutate();}", False)

    def test_local_std_alias_cannot_reuse_mutex_wrapper_identity(self):
        custom = ("pub mod sync{pub struct Mutex<T>(pub std::marker::PhantomData<T>);"
                  "pub struct Guard{pub value:crate::owner::Owner}"
                  "impl<T>Mutex<T>{pub fn lock(&self)->Result<Guard,()>{todo!()}}}")
        self.check("fn f(x:crate::custom::sync::Mutex<Holder>){use crate::custom as std;"
                   "let x:std::sync::Mutex<Holder>=x;let guard=x.lock().unwrap();"
                   "guard.value.mutate();}", None, custom)

    def test_local_std_module_cannot_reuse_mutex_wrapper_identity(self):
        self.check("fn f(x:std::sync::Mutex<Holder>){"
                   "mod std{pub mod sync{pub struct Mutex<T>(pub ::std::marker::PhantomData<T>);"
                   "pub struct Guard{pub value:crate::owner::Owner}"
                   "impl<T>Mutex<T>{pub fn lock(&self)->Result<Guard,()>{todo!()}}}}"
                   "let guard=x.lock().unwrap();guard.value.mutate();}", None)

    def test_local_alloc_and_core_aliases_remain_unresolved(self):
        self.check("fn f(items:crate::custom::vec::Vec<Other>){"
                   "use crate::custom as alloc;let items:alloc::vec::Vec<Other>=items;"
                   "for x in items{x.mutate();}}", None,
                   "pub mod vec{pub struct Vec<T>(pub std::marker::PhantomData<T>);}")
        self.check("fn f(item:crate::custom::option::Option<Other>){"
                   "use crate::custom as core;let item:core::option::Option<Other>=item;"
                   "let x=item.unwrap();x.mutate();}", None,
                   "pub mod option{pub struct Option<T>(pub std::marker::PhantomData<T>);"
                   "impl<T>Option<T>{pub fn unwrap(self)->crate::owner::Owner{todo!()}}}")

    def test_normalizer_marks_local_standard_spelling_as_unproved(self):
        for namespace in ("std", "alloc", "core"):
            with self.subTest(namespace=namespace):
                raw = {"x/src/lib.rs": "fn f(){use crate::custom as "+namespace+";"
                       "let x:"+namespace+"::option::Option<Other>=source();}"}
                model = n.NominalIndex(raw, raw, {"x":"x"})
                normal = model._normal["x/src/lib.rs"]
                self.assertTrue(any("__UnresolvedLocalStandard_" in code for code in normal))
                self.assertIsNone(h._simple_signature_type(
                    "__UnresolvedLocalStandard_"+namespace+"_option_Option<Other>"))


class FiniteInitializerAndCallbackSlotTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_initializer_precedes_its_same_named_binding(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(){let decision=decision()?;decision.mutate();}",expected,
                           "fn decision()->Result<"+selected+",()>{todo!()}")
        self.check("fn f(decision:Opaque){let decision=decision()?;decision.mutate();}",None,
                   "fn decision()->Result<Owner,()>{todo!()}")

    def test_later_value_binding_does_not_shadow_an_earlier_initializer(self):
        self.check("fn f(){let x=factory()?;let factory=opaque();x.mutate();}",True,
                   "fn factory()->Result<Owner,()>{todo!()}fn opaque()->Opaque{todo!()}")
        self.check("fn f(){let factory=opaque();let x=factory()?;x.mutate();}",None,
                   "fn factory()->Result<Owner,()>{todo!()}fn opaque()->Opaque{todo!()}")

    def test_closing_pipe_cannot_span_a_statement_into_a_factory_call(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(flag:bool,values:Vec<u8>){"
                           "let ignored=values.iter().map(|value| value).collect::<Vec<_>>();"
                           "let x=factory()?;if flag||flag{}x.mutate();}",expected,
                           "fn factory()->Result<"+selected+",()>{todo!()}")

    def test_actual_closure_parameter_still_shadows_a_same_named_free_function(self):
        self.check("fn f(items:Vec<Opaque>){items.iter().map(|factory|{"
                   "let x=factory()?;x.mutate();});}",None,
                   "fn factory()->Result<Owner,()>{todo!()}")

    def test_known_callback_self_slot_survives_an_unknown_generic_sibling(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            extra="impl "+selected+"{fn list<T>(&mut self,items:&[T],write:impl Fn(&mut Self,&T)){todo!()}}"
            with self.subTest(selected=selected):
                self.check("fn f(mut outer:"+selected+",items:&[Opaque]){"
                           "outer.list(items,|writer,item|{writer.mutate();});}",expected,extra)
        self.check("impl Owner{fn list<T>(&mut self,items:&[T],write:impl Fn(&mut Self,&T)){todo!()}}"
                   "fn f(mut outer:Owner,items:&[Opaque]){outer.list(items,|writer,item|{item.mutate();});}",None)

    def test_reader_self_callback_after_a_nested_callback_keeps_its_declared_type(self):
        extra=("impl Owner{fn list<T>(&mut self,limit:usize,read:impl Fn(&mut Self)->Result<T,()>)->Result<Vec<T>,()>{todo!()}"
               "fn number(&mut self)->Result<u8,()>{todo!()}}")
        self.check("fn f(mut r:Owner){r.list(128,|r|{"
                   "let members=r.list(128,Owner::number)?;"
                   "if members.windows(2).any(|pair|pair[0]>=pair[1]){return Err(());}"
                   "r.mutate();Ok(())});}",True,extra)


class FiniteArrayAnnotationAndCallbackArgumentsTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_array_annotation_preserves_semicolon_inside_the_type(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(){let items:["+selected+";2]=opaque();for x in items{x.mutate();}}",expected)
        self.check("fn f(x:&Owner){let x:[Opaque;2]=opaque();x.mutate();}",False)

    def test_callback_argument_slots_skip_parameter_commas(self):
        parts=h._call_argument_parts("items, move |writer, item| { writer.touch(item); }, next")
        self.assertEqual(parts,["items","move |writer, item| { writer.touch(item); }","next"])
        self.assertEqual(h._call_argument_parts("flag || other, callback"),["flag || other","callback"])
        self.assertEqual(h._call_argument_parts("|| { body(); }, next"),["|| { body(); }","next"])

    def test_each_declared_callback_slot_keeps_its_own_type(self):
        extra="struct Driver;impl Driver{fn call(&self, f:impl Fn(&Owner,&Other)){todo!()}}"
        self.check("fn f(d:Driver){d.call(|first,second|{first.mutate();});}",True,extra)
        self.check("fn f(d:Driver){d.call(|first,second|{second.mutate();});}",False,extra)
        self.check("struct Driver;impl Driver{fn call<T>(&self,f:impl Fn(&Owner,&T)){todo!()}}"
                   "fn f(d:Driver){d.call(|first,second|{second.mutate();});}",None)


class FiniteZippedKnownSlotTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_annotated_arrays_and_label_zip_preserve_each_known_slot(self):
        prefix=("fn f(a:Owner,b:Owner,other:Other){"
                "let manifests:[Owner;2]=[a,b];let snapshots:[Other;2]=opaque();"
                "for(((manifest,bundle),arm),snapshot)in manifests.iter()"
                ".zip([&other,&other]).zip([\"candidate\",\"fixed_expert\"]).zip(&snapshots){")
        for slot,expected in [("manifest",True),("bundle",False),("snapshot",False),("arm",None)]:
            with self.subTest(slot=slot):
                self.check(prefix+slot+".mutate();}}",expected)

    def test_unknown_array_slot_never_becomes_an_authority(self):
        self.check("fn f(value:Owner){for(first,second)in [value].iter().zip([opaque()]){first.mutate();}}",True)
        self.check("fn f(value:Owner){for(first,second)in [value].iter().zip([opaque()]){second.mutate();}}",None)
        self.check("fn f(value:Owner){for(first,second)in opaque().zip([value]){first.mutate();}}",None)

    def test_partial_zip_is_not_a_proved_complete_tuple(self):
        value="__ZippedIterator<__Tuple<AuthorityTarget,__Unknown>>"
        self.assertFalse(h._fully_proved_type(value))
        self.assertEqual(h._standard_iterated_type(value),"__Tuple<AuthorityTarget,__Unknown>")
        self.assertIsNone(h._standard_iterated_type("__Sequence<__Tuple<AuthorityTarget,u8>>"))


class FiniteArrayLiteralChainTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_direct_array_iteration_keeps_the_element_type(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(value:"+selected+"){for x in [value].iter(){x.mutate();}}",expected)

    def test_direct_array_chain_never_reuses_an_outer_shadow(self):
        self.check("fn f(x:&Owner,other:Other){for x in [other].iter(){x.mutate();}}",False)
        self.check("fn f(x:&Owner){for x in [opaque()].iter(){x.mutate();}}",None)


class FiniteWhereImplReceiverTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_where_impl_self_keeps_the_concrete_nominal_owner(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("trait Runtime{fn process(&mut self);}impl Runtime for "+selected+" where Self:Send{fn process(&mut self){self.mutate();}}",expected)

    def test_generic_where_impl_keeps_the_declared_field_owner(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                extra="struct Holder<W>{value:"+selected+",marker:std::marker::PhantomData<W>}trait Runtime{fn process(&mut self);}"
                self.check("impl<W> Runtime for Holder<W> where W:Send+FnMut()->u64{fn process(&mut self){self.value.mutate();}}",expected,extra)

    def test_where_output_bound_does_not_supply_the_receiver_type(self):
        extra="struct Holder<W>{value:Other,marker:std::marker::PhantomData<W>}trait Runtime{fn process(&mut self);}"
        self.check("impl<W> Runtime for Holder<W> where W:FnMut()->Owner+Send{fn process(&mut self){self.value.mutate();}}",False,extra)

    def test_inner_where_impl_does_not_inherit_outer_self(self):
        self.check("impl Owner{fn helper(&self){trait Runtime{fn process(&mut self);}impl Runtime for Other where Self:Send{fn process(&mut self){self.mutate();}}}}",False)

    def test_unsupported_tuple_self_is_not_an_outer_nominal_owner(self):
        self.check("trait Runtime{fn process(&mut self);}impl Runtime for (Owner,Other) where Self:Send{fn process(&mut self){self.0.mutate();}}",None)


class FiniteInnerImplSelfScopeTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_unsupported_inner_tuple_impl_shadows_outer_self(self):
        self.check("impl Owner{fn wrapper(&self){trait Local{fn mutate(&self);fn invoke(&self);}impl Local for (Other,u8) where Self:Send{fn mutate(&self){}fn invoke(&self){self.mutate();}}}}",None)

    def test_unsupported_inner_array_impl_shadows_outer_self(self):
        self.check("impl Owner{fn wrapper(&self){trait Local{fn mutate(&self);fn invoke(&self);}impl Local for [Other;1] where Self:Send{fn mutate(&self){}fn invoke(&self){self.mutate();}}}}",None)

    def test_impl_trait_return_does_not_replace_the_enclosing_self(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("impl "+selected+"{fn result(&self)->impl Copy{self.mutate();0u8}}",expected)

    def test_impl_trait_argument_does_not_replace_the_enclosing_self(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("impl "+selected+"{fn argument(&self,value:impl Copy){self.mutate();}}",expected)

    def test_completed_inner_impl_does_not_shadow_later_outer_self(self):
        self.check("impl Owner{fn wrapper(&self){trait Local{fn noop(&self);}impl Local for (Other,u8) where Self:Send{fn noop(&self){}}self.mutate();}}",True)


class FiniteBalancedImplHeaderTests(unittest.TestCase):
    check=FiniteOptionBlockAndTokioTests.check

    def test_spaced_function_output_bound_is_not_the_self_type(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                extra="struct Holder<W>{value:"+selected+",marker:std::marker::PhantomData<W>}trait Runtime{fn process(&mut self);}"
                self.check("impl<W> Runtime for Holder<W> where W: FnMut() -> Other + Send {fn process(&mut self){self.value.mutate();}}",expected,extra)

    def test_balanced_header_ends_generics_before_where_bounds(self):
        self.assertEqual(h._impl_header_self_type("<W> Runtime for Holder<W> where W: FnMut() -> Owner"),"Holder")
        self.assertEqual(h._impl_header_self_type("<W: FnMut() -> Owner> Holder<W>"),"Holder")
        self.assertIsNone(h._impl_header_self_type("<W> Runtime for (Owner,W) where W:Send"))
        self.assertIsNone(h._impl_header_self_type("Runtime for Holder<Owner> trailing"))


class FiniteStdDirectoryBuilderTests(unittest.TestCase):
    def check(self,body,expected,modules=None,standard_trait=True):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;" if modules else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn create(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+("use std::os::unix::fs::DirBuilderExt;" if standard_trait else "")+body}
        raw.update(modules or {})
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","create",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","create",fields,source_path="x/src/caller.rs"),expected)

    def test_standard_directory_builder_stays_a_filesystem_builder(self):
        self.check('fn f(){std::fs::DirBuilder::new().create("path");}',False)
        self.check('fn f(){std::fs::DirBuilder::new().mode(0o700).create("path");}',False)

    def test_mode_requires_its_actual_standard_trait_import(self):
        self.check('fn f(){std::fs::DirBuilder::new().mode(0o700).create("path");}',None,standard_trait=False)

    def test_local_std_alias_is_not_the_standard_builder(self):
        custom="pub mod fs{pub struct DirBuilder;impl DirBuilder{pub fn new()->Self{Self}pub fn mode(self,n:u32)->crate::owner::Owner{crate::owner::Owner}}}"
        self.check('fn f(){use crate::custom as std;std::fs::DirBuilder::new().mode(0o700).create();}',None,{"x/src/custom.rs":custom})

    def test_local_extension_trait_cannot_use_an_outer_standard_import(self):
        custom="pub trait DirBuilderExt{fn mode(&mut self,n:u32)->crate::owner::Owner;}impl DirBuilderExt for std::fs::DirBuilder{fn mode(&mut self,n:u32)->crate::owner::Owner{crate::owner::Owner}}"
        self.check('fn f(){use crate::custom::DirBuilderExt;std::fs::DirBuilder::new().mode(0o700).create();}',None,{"x/src/custom.rs":custom})

    def test_unresolved_extension_import_cannot_prove_mode(self):
        self.check('use missing::DirBuilderExt;fn f(){std::fs::DirBuilder::new().mode(0o700).create();}',None,standard_trait=False)

    def test_known_source_factory_returning_owner_remains_a_caller(self):
        self.check("struct Factory;impl Factory{fn new()->Self{Self}fn mode(self,n:u32)->Owner{Owner}}fn f(){Factory::new().mode(0o700).create();}",True)


class FiniteDirectoryModeCompetitionTests(unittest.TestCase):
    check=FiniteStdDirectoryBuilderTests.check

    def test_by_value_local_mode_cannot_inherit_the_standard_mutable_return(self):
        trait="pub trait ConsumingMode{fn mode(self,n:u32)->crate::owner::Owner;}impl ConsumingMode for std::fs::DirBuilder{fn mode(self,n:u32)->crate::owner::Owner{crate::owner::Owner}}"
        self.check('use crate::custom::ConsumingMode;fn f(){std::fs::DirBuilder::new().mode(0o700).create();}',None,{"x/src/custom.rs":trait})
        self.check(trait+'fn f(){std::fs::DirBuilder::new().mode(0o700).create();}',None)


class FiniteCrossModuleDerivedCloneTests(unittest.TestCase):
    def check(self, declared, body, expected, extras=None):
        raw={"x/src/lib.rs":"mod owner;mod state;mod caller;"+("mod custom;" if extras else ""),
             "x/src/owner.rs":"#[derive(Clone)]pub struct Owner;impl Owner{pub fn complete(&self){}}",
             "x/src/state.rs":declared,
             "x/src/caller.rs":"use crate::owner::Owner;use crate::state::State;"+body}
        raw.update(extras or {})
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs"),expected)

    def test_unrelated_derived_state_does_not_become_authority(self):
        self.check("#[derive(Clone)]pub struct State;impl State{pub fn complete(&self){}}",
                   "impl State{fn reduce(&self){let next=self.clone();next.complete();}}",False)

    def test_target_derived_clone_still_counts(self):
        self.check("pub struct State;","fn f(x:&Owner){let next=x.clone();next.complete();}",True)

    def test_source_clone_returning_authority_is_not_identity(self):
        self.check("pub struct State;impl State{pub fn clone(&self)->crate::owner::Owner{crate::owner::Owner}}",
                   "fn f(x:&State){let next=x.clone();next.complete();}",True)

    def test_visible_by_value_clone_competitor_is_unresolved(self):
        trait="pub trait AlternateClone{fn clone(self)->crate::owner::Owner;}impl AlternateClone for crate::state::State{fn clone(self)->crate::owner::Owner{crate::owner::Owner}}"
        self.check("#[derive(Clone)]pub struct State;",
                   "use crate::custom::AlternateClone;fn f(x:State){let next=x.clone();next.complete();}",None,
                   {"x/src/custom.rs":trait})

    def test_macro_import_cannot_prove_the_builtin_derive(self):
        self.check("#[macro_use]extern crate custom_derive;#[derive(Clone)]pub struct State;",
                   "fn f(x:State){let next=x.clone();next.complete();}",None)

    def test_opaque_clone_remains_unresolved(self):
        self.check("pub struct State;","fn f(x:State){let next=x.clone();next.complete();}",None)


class FiniteScopedGenericAliasTests(unittest.TestCase):
    def check(self, alias, item, expected, imports="use crate::result::Alias as CodexResult;", extra=""):
        raw={"x/src/lib.rs":"mod owner;mod other;mod result;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn borrow(&self){}}",
             "x/src/other.rs":"pub struct Other;",
             "x/src/result.rs":alias,
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+imports+extra+item}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","borrow",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","borrow",fields,source_path="x/src/caller.rs"),expected)

    def test_result_alias_retains_its_declared_successful_type(self):
        for value,expected in [("Owner",True),("Other",False)]:
            with self.subTest(value=value):
                self.check("pub type Alias<T> = std::result::Result<T,()>;",
                           "struct Host;impl Host{async fn subscribe(&self)->CodexResult<"+value+">{todo!()}async fn run(&self){match self.subscribe().await{Ok(mut receiver)=>{receiver.borrow();},Err(_)=>{}}}}",expected)

    def test_same_name_option_alias_is_not_assumed_result(self):
        self.check("pub type Alias<T> = std::option::Option<T>;",
                   "struct Host;impl Host{fn subscribe(&self)->CodexResult<Owner>{todo!()}fn run(&self){if let Some(receiver)=self.subscribe(){receiver.borrow();}}}",True)

    def test_nested_result_option_alias_projects_both_wrappers(self):
        self.check("pub type Alias<T> = std::result::Result<std::option::Option<T>,()>;",
                   "struct Host;impl Host{fn subscribe(&self)->CodexResult<Owner>{todo!()}fn run(&self){match self.subscribe(){Ok(Some(receiver))=>{receiver.borrow();},_=>{}}}}",True)

    def test_unresolved_generic_alias_is_not_a_success_wrapper(self):
        self.check("","struct Host;impl Host{fn subscribe(&self)->CodexResult<Owner>{todo!()}fn run(&self){if let Ok(receiver)=self.subscribe(){receiver.borrow();}}}",None)

    def test_nominal_wrapper_is_not_unwrapped_as_an_alias(self):
        self.check("pub struct Alias<T>{pub value:T}",
                   "struct Host;impl Host{fn subscribe(&self)->CodexResult<Owner>{todo!()}fn run(&self){if let Ok(receiver)=self.subscribe(){receiver.borrow();}}}",None)


class FiniteExplicitDeriveImportTests(unittest.TestCase):
    def check(self, imported):
        raw={"x/src/lib.rs":"mod owner;mod state;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn complete(&self){}}",
             "x/src/state.rs":imported+"#[derive(Clone)]pub struct State;",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::state::State;impl State{fn f(&self){let x=self.clone();x.complete();}}"}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"custom_derive":{"custom_derive"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(lexical["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs")

    def test_named_external_clone_derive_is_not_the_builtin(self):
        self.check("use custom_derive::Clone;")

    def test_renamed_external_clone_derive_is_not_the_builtin(self):
        self.check("use custom_derive::MakeClone as Clone;")


class FiniteExternalConnectorReturnTests(unittest.TestCase):
    def check(self, item, expected, extra=None, imports="use openssl::ssl::SslConnector;"):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;" if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn connect(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+imports+item}
        raw.update(extra or {})
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"openssl":{"openssl"},"opaque":{"opaque"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","connect",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","connect",fields,source_path="x/src/caller.rs"),expected)

    def test_external_connector_configuration_keeps_its_nominal_return(self):
        self.check("struct Wrapper{connector:SslConnector}impl Wrapper{fn f(&self){let ssl=self.connector.configure()?.use_server_name_indication(true).verify_hostname(true);ssl.connect();}}",False)

    def test_source_same_name_factory_can_return_the_authority(self):
        custom="pub struct SslConnector;impl SslConnector{pub fn configure(&self)->Result<crate::owner::Owner,()>{todo!()}}"
        self.check("fn f(c:&SslConnector){let ssl=c.configure()?;ssl.connect();}",True,{"x/src/custom.rs":custom},"use crate::custom::SslConnector;")

    def test_by_value_configure_trait_competition_remains_unresolved(self):
        custom="pub trait Override{fn configure(self)->Result<crate::owner::Owner,()>;}impl Override for openssl::ssl::SslConnector{fn configure(self)->Result<crate::owner::Owner,()>{todo!()}}"
        self.check("use crate::custom::Override;fn f(c:SslConnector){let ssl=c.configure()?;ssl.connect();}",None,{"x/src/custom.rs":custom})

    def test_unproved_external_extension_trait_is_not_assumed_absent(self):
        self.check("use opaque::Override;fn f(c:SslConnector){let ssl=c.configure()?;ssl.connect();}",None)

    def test_unsupported_configuration_method_remains_unresolved(self):
        self.check("fn f(c:SslConnector){let ssl=c.configure()?.other_configuration();ssl.connect();}",None)

    def test_unknown_factory_is_not_an_external_connector(self):
        self.check("fn f(c:Unknown){let ssl=c.configure()?;ssl.connect();}",None)


class FiniteTurbofishOwnerTests(unittest.TestCase):
    def check(self, call, expected, extra=""):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner<T>(T);impl<T>Owner<T>{pub fn new()->Self{todo!()}}",
             "x/src/other.rs":"pub struct Other<T>(T);impl<T>Other<T>{pub fn new()->Self{todo!()}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+extra+"fn f(){"+call+"}"}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","new",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","new",fields,source_path="x/src/caller.rs"),expected)

    def test_authority_turbofish_call_and_function_item_are_retained(self):
        for expression in ["let x=Owner::<u8>::new();","let factory=Owner::<u8>::new;"]:
            with self.subTest(expression=expression):self.check(expression,True)

    def test_other_nominal_generic_owner_does_not_become_its_argument(self):
        self.check("let x=Other::<Owner<u8>>::new();",False)

    def test_standard_hashmap_arguments_are_not_the_angle_self_type(self):
        self.check("let x=std::collections::HashMap::<u8,Other<(u8,u8)>>::new();",False)

    def test_unknown_generic_owner_and_trait_qualified_form_remain_unresolved(self):
        for expression in ["let x=Unknown::<Other<u8>>::new();","let x=<Owner<u8> as Unknown>::new();"]:
            with self.subTest(expression=expression):self.check(expression,None)


class FiniteRepeatedFileModuleTests(unittest.TestCase):
    def check(self, shared, expected):
        raw={"x/src/lib.rs":'mod owner;#[path="shared.rs"]mod first;#[path="shared.rs"]mod second;',
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn create(&self){}}",
             "x/src/shared.rs":"use crate::owner::Owner;use std::os::unix::fs::DirBuilderExt;"+shared}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        self.assertEqual(len(model.file_contexts["x/src/shared.rs"]),2)
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/shared.rs"],"Owner","create",fields,source_path="x/src/shared.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/shared.rs"],"Owner","create",fields,source_path="x/src/shared.rs"),expected)

    def test_identical_whole_file_registrations_prove_the_same_standard_trait(self):
        self.check("fn f(){std::fs::DirBuilder::new().mode(0o700).create();}",False)

    def test_distinct_module_nominals_are_bound_to_their_own_variant(self):
        self.check("#[derive(Clone)]struct State;impl State{fn f(&self){let next=self.clone();next.create();}}",False)

    def test_repeated_registration_does_not_prove_opaque_receivers(self):
        self.check("fn f(x:Unknown){x.create();}",None)

    def test_repeated_registration_preserves_method_competition_refusal(self):
        self.check("trait Override{fn mode(self,x:u32)->Owner;}impl Override for std::fs::DirBuilder{fn mode(self,x:u32)->Owner{todo!()}}fn f(){std::fs::DirBuilder::new().mode(0o700).create();}",None)


class FiniteUnprovedNominalReceiverTests(unittest.TestCase):
    def check(self, item, expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn create(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn create(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+item}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","create",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","create",fields,source_path="x/src/caller.rs"),expected)

    def test_unexpanded_macro_alias_is_not_a_proved_other_type(self):
        self.check("macro_rules! define_type{()=>{type Unknown=crate::owner::Owner;}}define_type!();fn f(x:Unknown){x.create();}",None)

    def test_explicit_authority_alias_keeps_its_declared_nominal(self):
        self.check("type Known=Owner;fn f(x:Known){x.create();}",True)

    def test_explicit_other_alias_keeps_its_declared_nominal(self):
        self.check("type Known=Other;fn f(x:Known){x.create();}",False)


class FiniteNestedLetElseVariantTests(unittest.TestCase):
    def check(self, item, expected, payload="Owner"):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn complete(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn complete(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;enum State{Running(Box<"+payload+">),Absent}"+item}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs"),expected)

    def test_mut_some_owner_is_bound_only_after_the_complete_else(self):
        self.check("fn f(input:Option<Owner>){let Some(mut value)=input else{return;};value.complete();}",True)

    def test_mut_some_other_shadows_an_outer_authority(self):
        self.check("fn f(value:&Owner,input:Option<Other>){let Some(mut value)=input else{return;};value.complete();}",False)

    def test_nested_option_enum_and_box_preserve_the_owner_slot(self):
        self.check("fn f(input:Option<State>){let Some(State::Running(value))=input else{return;};value.complete();}",True)

    def test_nested_option_enum_other_does_not_inherit_outer_owner(self):
        self.check("fn f(value:&Owner,input:Option<State>){let Some(State::Running(value))=input else{return;};value.complete();}",False,"Other")

    def test_else_body_still_uses_the_outer_binding(self):
        self.check("fn f(value:&Owner,input:Option<Other>){let Some(mut value)=input else{value.complete();return;};}",True)

    def test_unproved_nested_initializer_stays_unknown(self):
        self.check("fn f(value:&Owner){let Some(State::Running(value))=opaque() else{return;};value.complete();}",None)


class FiniteLifetimeEnumSlotsTests(unittest.TestCase):
    def check(self, declaration, body, expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+declaration+body}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_lifetime_enum_four_slots_keep_authority_slot(self):
        self.check("enum Action<'a>{Checkpoint(&'a Owner,u64,Other,Other)}",
                   "fn f(action:Action<'_>){match action{Action::Checkpoint(owner,_,_,_)=>owner.mutate()}}",True)

    def test_lifetime_enum_four_slots_do_not_inherit_outer_authority(self):
        self.check("enum Action<'a>{Checkpoint(&'a Other,u64,Other,Other)}",
                   "fn f(owner:&Owner,action:Action<'_>){match action{Action::Checkpoint(owner,_,_,_)=>owner.mutate()}}",False)

    def test_two_slots_are_distinct_from_one_tuple_payload(self):
        self.check("enum Action<'a>{Pair((&'a Owner,&'a Other))}",
                   "fn f(action:Action<'_>){match action{Action::Pair((owner,_))=>owner.mutate()}}",True)

    def test_unproved_component_does_not_poison_a_separate_known_slot(self):
        self.check("enum Action<'a>{Pair(Unknown,&'a Owner)}",
                   "fn f(action:Action<'_>){match action{Action::Pair(_,owner)=>owner.mutate()}}",True)

    def test_unproved_receiver_slot_refuses(self):
        self.check("enum Action<'a>{Pair(Unknown,&'a Other)}",
                   "fn f(action:Action<'_>){match action{Action::Pair(owner,_)=>owner.mutate()}}",None)

    def test_type_generic_enum_payload_remains_unproved(self):
        self.check("enum Action<T>{Pair(T,Other)}",
                   "fn f(action:Action<Owner>){match action{Action::Pair(owner,_)=>owner.mutate()}}",None)


class FiniteGuardedTupleProjectionTests(unittest.TestCase):
    def check(self, first, guard, expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner{pub pin:u64}impl Owner{pub fn revalidate(&self){}}",
             "x/src/other.rs":"pub struct Other{pub pin:u64}impl Other{pub fn revalidate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;fn f(original:&Owner,values:(Option<&"+first+">,Option<&u64>)){match values{(Some(original),Some(pin)) if "+guard+"=>original.revalidate(),_=>{}}}"}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","revalidate",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","revalidate",fields,source_path="x/src/caller.rs"),expected)

    def test_guarded_first_option_slot_preserves_authority(self):
        self.check("Owner","&original.pin == pin",True)

    def test_guarded_other_slot_shadows_outer_authority(self):
        self.check("Other","&original.pin == pin",False)

    def test_unsupported_guard_call_does_not_certify_binding(self):
        self.check("Owner","guard(original,pin)",None)

    def test_guard_on_unbound_outer_name_remains_unproved(self):
        self.check("Owner","&outer.pin == pin",None)


class FiniteSameModuleAlternativeFieldTests(unittest.TestCase):
    def check(self, left, right, selected, expected):
        raw={"x/src/lib.rs":"mod owner;mod other;#[cfg(unix)]#[path=\"left.rs\"]mod backend;#[cfg(windows)]#[path=\"right.rs\"]mod backend;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/left.rs":"use crate::owner::Owner;use crate::other::Other;"+left,
             "x/src/right.rs":"use crate::owner::Owner;use crate::other::Other;"+right}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        path="x/src/"+selected+".rs"
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical[path],"Owner","mutate",fields,source_path=path)
        else:
            self.assertEqual(h.has_authority_call(lexical[path],"Owner","mutate",fields,source_path=path),expected)

    def test_exact_local_struct_authority_field(self):
        self.check("struct Holder{value:Owner}fn f(x:Holder){x.value.mutate();}",
                   "struct Holder{value:Other}","left",True)

    def test_exact_local_struct_other_field(self):
        self.check("struct Holder{value:Other}fn f(x:Holder){x.value.mutate();}",
                   "struct Holder{value:Owner}","left",False)

    def test_exact_local_tuple_field(self):
        self.check("struct Holder(Other);fn f(x:Holder){x.0.mutate();}",
                   "struct Holder(Owner);","left",False)

    def test_conflicting_declarations_in_one_source_stay_unknown(self):
        self.check("#[cfg(unix)]struct Holder{value:Owner}#[cfg(windows)]struct Holder{value:Other}fn f(x:Holder){x.value.mutate();}",
                   "","left",None)

    def test_absent_local_declaration_cannot_choose_a_foreign_alternative(self):
        self.check("fn f(x:Holder){x.value.mutate();}",
                   "#[cfg(unix)]struct Holder{value:Owner}#[cfg(windows)]struct Holder{value:Other}","left",None)


class FiniteNumericTupleReceiverTests(unittest.TestCase):
    def check(self, item, expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;struct Pair(Owner,Other);"+item}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_first_tuple_field_is_authority(self):
        self.check("fn f(x:Pair){x.0.mutate();}",True)

    def test_second_tuple_field_is_other(self):
        self.check("fn f(x:Pair){x.1.mutate();}",False)

    def test_self_tuple_field_uses_the_impl_owner(self):
        self.check("impl Pair{fn f(&self){self.0.mutate();}}",True)

    def test_out_of_range_tuple_slot_does_not_choose_an_existing_slot(self):
        self.check("fn f(x:Pair){x.2.mutate();}",None)


class FiniteTokioMapProjectionTests(unittest.TestCase):
    def check(self, item, expected, dependency=True):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;use tokio::sync::Mutex;use std::collections::HashMap;"+item}
        lexical={p:v._strip_rust_non_code(source)for p,source in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"tokio":{"tokio"}}} if dependency else {"x":{}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)


    def test_tokio_guard_field_preserves_authority(self):
        self.check("struct Holder{value:Owner}async fn f(x:Mutex<Holder>){let guard=x.lock().await;guard.value.mutate();}",True)

    def test_tokio_guard_field_preserves_other(self):
        self.check("struct Holder{value:Other}async fn f(x:Mutex<Holder>){let guard=x.lock().await;guard.value.mutate();}",False)

    def test_tokio_map_nested_option_enum_and_box(self):
        self.check("enum Entry{Running(Box<Owner>)}async fn f(x:Mutex<HashMap<u64,Entry>>){let mut guard=x.lock().await;let Some(Entry::Running(value))=guard.get_mut(&1)else{return;};value.mutate();}",True)

    def test_map_other_does_not_inherit_outer_authority(self):
        self.check("fn f(value:&Owner,x:&mut HashMap<u64,Other>){let Some(value)=x.get_mut(&1)else{return;};value.mutate();}",False)

    def test_map_values_mut_preserves_value_receiver(self):
        self.check("fn f(x:&mut HashMap<u64,Owner>){for value in x.values_mut(){value.mutate();}}",True)

    def test_local_tokio_namespace_does_not_become_standard(self):
        self.check("async fn f(x:Mutex<Owner>){use crate::custom as tokio;let x:tokio::sync::Mutex<Other>=x;let guard=x.lock().await;guard.mutate();}",None)

    def test_competing_local_lock_method_remains_unproved(self):
        self.check("trait Competing{fn lock(self)->Owner;}async fn f(x:Mutex<Other>){let guard=x.lock();guard.mutate();}",None)

    def test_unsupported_container_method_remains_unproved(self):
        self.check("fn f(x:&mut HashMap<u64,Owner>){let value=x.unproved();value.mutate();}",None)


class FiniteTokioDependencyRefusalTests(unittest.TestCase):
    def test_unregistered_external_dependency_cannot_prove_a_standard_mutex(self):
        FiniteTokioMapProjectionTests().check("async fn f(x:Mutex<Owner>){let guard=x.lock().await;guard.mutate();}",None,dependency=False)


class FiniteBlockDirectoryExtensionTests(unittest.TestCase):
    def check(self, source, expected):
        raw={"x/src/lib.rs":"mod owner;mod caller;","x/src/owner.rs":"pub struct Owner;impl Owner{pub fn create(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use std::fs::DirBuilder;"+source}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()};model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","create",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","create",fields,source_path="x/src/caller.rs"),expected)

    def test_explicit_block_extension_then_recursive_builder(self):
        self.check('fn f(){#[cfg(unix)]{use std::os::unix::fs::DirBuilderExt;DirBuilder::new().mode(0o700).recursive(true).create("x");}}',False)

    def test_inherent_recursive_needs_no_extension_import(self):
        self.check('fn f(){DirBuilder::new().recursive(true).create("x");}',False)

    def test_import_in_a_finished_sibling_block_is_not_visible(self):
        self.check('fn f(){{use std::os::unix::fs::DirBuilderExt;}DirBuilder::new().mode(0o700).create("x");}',None)

    def test_competing_recursive_method_stays_unproved(self):
        self.check('trait Competing{fn recursive(self,b:bool)->Owner;}fn f(){DirBuilder::new().recursive(true).create("x");}',None)

class FiniteStandardVecConstructorTests(unittest.TestCase):
    def check(self, item, expected):
        raw={"x/src/lib.rs":"mod owner;mod caller;","x/src/owner.rs":"pub struct Owner;impl Owner{pub fn new(){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+item}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()};model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","new",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","new",fields,source_path="x/src/caller.rs"),expected)

    def test_vec_unit_new_names_vec_itself(self):
        self.check("fn f(){let _=std::vec::Vec::<()>::new();}",False)

    def test_vec_authority_argument_is_not_the_constructor_owner(self):
        self.check("fn f(){let _=std::vec::Vec::<Owner>::new();}",False)

    def test_authority_constructor_stays_authority(self):
        self.check("fn f(){let _=Owner::new();}",True)


class FiniteKnownCloneImportKindsTests(unittest.TestCase):
    def check(self, imported, parameter, expected, extra=""):
        raw={"x/src/lib.rs":"mod owner;mod state;mod caller;",
             "x/src/owner.rs":"#[derive(Clone)]pub struct Owner;impl Owner{pub fn complete(&self){}}",
             "x/src/state.rs":"#[derive(Clone)]pub struct State;impl State{pub fn complete(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::state::State;"+imported+extra+
                 "fn f(x:"+parameter+"){let y=x.clone();y.complete();}"}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        deps={name:{name}for name in ("serde","uuid","tokio","tokio_util","tracing","alien")}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":deps})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","complete",fields,source_path="x/src/caller.rs"),expected)

    def test_pinned_non_competing_imports_preserve_unrelated_derived_clone(self):
        self.check("use serde::Serialize;use uuid::Uuid;use tokio::sync::{Notify,mpsc,watch};use tokio_util::sync::CancellationToken;use tracing::warn;","State",False)

    def test_pinned_non_competing_imports_preserve_authority_clone(self):
        self.check("use serde::Serialize;use uuid::Uuid;use tokio::sync::{Notify,mpsc,watch};use tokio_util::sync::CancellationToken;use tracing::warn;","Owner",True)

    def test_unreviewed_external_trait_does_not_prove_clone_identity(self):
        self.check("use serde::Serialize;use alien::Opaque;","State",None)

    def test_source_trait_with_clone_is_still_not_certified_as_identity(self):
        self.check("use serde::Serialize;","State",None,
                   "trait Rival{fn clone(self)->Owner;}impl Rival for State{fn clone(self)->Owner{Owner}}")

    def test_macro_use_remains_unproved_with_known_imports(self):
        self.check("use serde::Serialize;#[macro_use]extern crate alien;","State",None)


class FiniteSqlitePoolAcquisitionTests(unittest.TestCase):
    def check(self, source, expected, extra=None, dependency=True):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn close(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+source}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        deps={"x":{"sqlx":{"sqlx"},"alien":{"alien"}}}if dependency else {"x":{}}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies=deps)
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","close",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","close",fields,source_path="x/src/caller.rs"),expected)

    def test_locked_pool_acquire_await_result_yields_a_connection(self):
        self.check("use sqlx::{Row,SqlitePool,SqliteConnection};use sqlx::sqlite::SqliteRow;async fn f(p:SqlitePool)->Result<(),()>{let c=p.acquire().await?;c.close().await;Ok(())}",False)

    def test_direct_authority_close_is_unchanged(self):
        self.check("fn f(p:Owner){p.close();}",True)

    def test_opaque_external_acquire_trait_blocks_the_contract(self):
        self.check("use sqlx::SqlitePool;use alien::Acquire;async fn f(p:SqlitePool){let c=p.acquire().await.unwrap();c.close();}",None)

    def test_source_acquire_competitor_blocks_the_contract(self):
        self.check("use sqlx::SqlitePool;trait Competing{fn acquire(self)->Owner;}async fn f(p:SqlitePool){let c=p.acquire().await.unwrap();c.close();}",None)

    def test_local_same_spelled_pool_uses_its_own_return(self):
        self.check("use crate::custom::SqlitePool;async fn f(p:SqlitePool){let c=p.acquire().await.unwrap();c.close();}",True,
                   {"x/src/custom.rs":"pub struct SqlitePool;impl SqlitePool{pub async fn acquire(&self)->Result<crate::owner::Owner,()>{Ok(crate::owner::Owner)}}"})


class FiniteWindowsOpenOptionsTests(unittest.TestCase):
    def check(self, source, expected, extra=None):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+source}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"windows_sys":{"windows_sys"},"anyhow":{"anyhow"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)

    def test_windows_three_extension_chain_preserves_open_options(self):
        self.check('use std::fs::OpenOptions;use std::os::windows::fs::OpenOptionsExt;fn f(){OpenOptions::new().access_mode(1).share_mode(3).custom_flags(4).open("x");}',False)

    def test_all_exact_locked_imports_are_not_extension_traits(self):
        self.check("use anyhow::Result;use windows_sys::Win32::Foundation::HLOCAL;use windows_sys::Win32::Foundation::LocalFree;use windows_sys::Win32::Security::ACCESS_ALLOWED_ACE;use windows_sys::Win32::Security::ACE_HEADER;use windows_sys::Win32::Security::ACL;use windows_sys::Win32::Security::ACL_SIZE_INFORMATION;use windows_sys::Win32::Security::AclSizeInformation;use windows_sys::Win32::Security::Authorization::EXPLICIT_ACCESS_W;use windows_sys::Win32::Security::Authorization::GetSecurityInfo;use windows_sys::Win32::Security::Authorization::SET_ACCESS;use windows_sys::Win32::Security::Authorization::SE_FILE_OBJECT;use windows_sys::Win32::Security::Authorization::SetEntriesInAclW;use windows_sys::Win32::Security::Authorization::SetSecurityInfo;use windows_sys::Win32::Security::Authorization::TRUSTEE_IS_SID;use windows_sys::Win32::Security::Authorization::TRUSTEE_W;use windows_sys::Win32::Security::CONTAINER_INHERIT_ACE;use windows_sys::Win32::Security::CheckTokenMembership;use windows_sys::Win32::Security::DACL_SECURITY_INFORMATION;use windows_sys::Win32::Security::EqualSid;use windows_sys::Win32::Security::GENERIC_MAPPING;use windows_sys::Win32::Security::GetAce;use windows_sys::Win32::Security::GetAclInformation;use windows_sys::Win32::Security::GetLengthSid;use windows_sys::Win32::Security::INHERIT_ONLY_ACE;use windows_sys::Win32::Security::IsValidSid;use windows_sys::Win32::Security::MapGenericMask;use windows_sys::Win32::Security::OBJECT_INHERIT_ACE;use windows_sys::Win32::Storage::FileSystem::BY_HANDLE_FILE_INFORMATION;use windows_sys::Win32::Storage::FileSystem::FILE_ALL_ACCESS;use windows_sys::Win32::Storage::FileSystem::FILE_ATTRIBUTE_REPARSE_POINT;use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_BACKUP_SEMANTICS;use windows_sys::Win32::Storage::FileSystem::FILE_FLAG_OPEN_REPARSE_POINT;use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_EXECUTE;use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_READ;use windows_sys::Win32::Storage::FileSystem::FILE_GENERIC_WRITE;use windows_sys::Win32::Storage::FileSystem::FILE_READ_ATTRIBUTES;use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_READ;use windows_sys::Win32::Storage::FileSystem::FILE_SHARE_WRITE;use windows_sys::Win32::Storage::FileSystem::GetFileInformationByHandle;use windows_sys::Win32::Storage::FileSystem::READ_CONTROL;use windows_sys::Win32::Storage::FileSystem::SYNCHRONIZE;use windows_sys::Win32::Storage::FileSystem::WRITE_DAC;"+'use std::fs::OpenOptions;use std::os::windows::fs::OpenOptionsExt;fn f(){OpenOptions::new().access_mode(1).share_mode(3).custom_flags(4).open("x");}',False)

    def test_unknown_external_method_trait_is_not_accepted(self):
        self.check('use std::fs::OpenOptions;use std::os::windows::fs::OpenOptionsExt;use alien::Access;fn f(){OpenOptions::new().access_mode(1).open("x");}',None)

    def test_local_competing_by_value_extension_is_not_accepted(self):
        self.check('use std::fs::OpenOptions;use std::os::windows::fs::OpenOptionsExt;trait Competing{fn access_mode(self,x:u32)->Owner;}fn f(){OpenOptions::new().access_mode(1).open("x");}',None)

    def test_missing_exact_extension_import_stays_unknown(self):
        self.check('use std::fs::OpenOptions;fn f(){OpenOptions::new().access_mode(1).open("x");}',None)

    def test_source_same_named_builder_uses_its_actual_return(self):
        self.check('use crate::custom::OpenOptions;fn f(){OpenOptions::new().access_mode(1).open();}',True,
                   {"x/src/custom.rs":"pub struct OpenOptions;impl OpenOptions{pub fn new()->Self{Self}pub fn access_mode(self,x:u32)->crate::owner::Owner{crate::owner::Owner}}"})


class FiniteMutexGuardOptionViewTests(unittest.TestCase):
    def check(self, declaration, call, expected):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn revalidate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use std::sync::Mutex;struct Other;impl Other{fn revalidate(&self){}}"+declaration+call}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","revalidate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","revalidate",fields,source_path="x/src/caller.rs"),expected)

    def test_guard_option_as_ref_preserves_the_actual_payload(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("struct Pending{proposal:"+selected+"}",
                    "fn f(value:Mutex<Option<Pending>>)->Result<(),()>{let guard=value.try_lock().map_err(|_|())?;let pending=guard.as_ref().ok_or(())?;pending.proposal.revalidate();Ok(())}",expected)

    def test_guard_option_as_mut_preserves_the_actual_payload(self):
        self.check("struct Pending{proposal:Owner}",
            "fn f(value:Mutex<Option<Pending>>){let mut guard=value.lock().unwrap();let pending=guard.as_mut().unwrap();pending.proposal.revalidate();}",True)

    def test_unknown_extension_on_the_guard_is_not_skipped(self):
        self.check("use alien::GuardView;struct Pending{proposal:Other}",
            "fn f(value:Mutex<Option<Pending>>){let guard=value.lock().unwrap();let pending=guard.as_ref().unwrap();pending.proposal.revalidate();}",None)

    def test_local_competing_view_is_not_the_option_view(self):
        self.check("struct Pending{proposal:Other}trait View{fn as_ref(self)->Option<Owner>;}",
            "fn f(value:Mutex<Option<Pending>>){let guard=value.lock().unwrap();let pending=guard.as_ref().unwrap();pending.revalidate();}",None)


class FiniteModuleRegistrationContextTests(unittest.TestCase):
    def model(self, reverse=False, edition="2015"):
        declarations=('#[cfg(windows)]#[path="windows.rs"]mod imp;'
                      '#[cfg(not(windows))]#[path="openssl.rs"]mod imp;')
        if reverse:
            declarations=('#[cfg(not(windows))]#[path="openssl.rs"]mod imp;'
                          '#[cfg(windows)]#[path="windows.rs"]mod imp;')
        raw={"x/src/lib.rs":"extern crate foreign;pub enum Protocol{One}mod owner;mod caller;"+declarations,
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/openssl.rs":"use Protocol;pub struct Holder{value:Protocol}pub type Selected=crate::owner::Owner;",
             "x/src/windows.rs":"use foreign::Protocol;pub struct Holder{value:Protocol}pub struct Other;pub type Selected=Other;",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::imp::Selected;fn f(x:Selected){x.mutate();}"}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        return n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"foreign":{"foreign"}}},editions={"x":edition}),lex

    def test_each_registration_keeps_its_own_imports(self):
        model,_=self.model()
        root=model.tokens["@x/src/lib.rs::Protocol"]
        foreign=model.tokens["@external:foreign::Protocol"]
        self.assertIn("value:"+root,model._normal["x/src/openssl.rs"][0])
        self.assertNotIn(foreign,model._normal["x/src/openssl.rs"][0])
        self.assertIn("value:"+foreign,model._normal["x/src/windows.rs"][0])

    def test_registration_order_cannot_change_the_lexical_binding(self):
        first,_=self.model();second,_=self.model(reverse=True)
        for path in ("x/src/openssl.rs","x/src/windows.rs","x/src/caller.rs"):
            self.assertEqual(first._normal[path],second._normal[path])

    def test_outside_reference_keeps_cfg_alternatives_unresolved(self):
        model,lex=self.model()
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        self.assertEqual(len(model.resolve("@x/src/lib.rs::imp","Selected")),2)

    def test_edition_2024_does_not_get_a_2015_root_import(self):
        model,_=self.model(edition="2024")
        root=model.tokens["@x/src/lib.rs::Protocol"]
        self.assertNotIn("value:"+root,model._normal["x/src/openssl.rs"][0])

    def test_context_is_restored_after_each_normalization(self):
        model,_=self.model()
        self.assertEqual(getattr(model,"_resolution_overrides",{}),{})
        before=model.resolve("@x/src/lib.rs::imp","Protocol")
        model._normalize_file("x/src/openssl.rs")
        self.assertEqual(before,model.resolve("@x/src/lib.rs::imp","Protocol"))

    def test_real_cargo_missing_edition_is_bound_as_2015(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            (root/"x/src").mkdir(parents=True)
            (root/"x/Cargo.toml").write_text('[package]\nname="x"\nversion="0.1.0"\n')
            raw={"x/src/lib.rs":"pub struct Protocol;mod child;",
                 "x/src/child.rs":"use Protocol;pub struct Holder{value:Protocol}"}
            for path,code in raw.items():(root/path).write_text(code)
            lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
            model=v._build_nominal_index(root,lex,raw,lex)
            self.assertEqual(model.editions["x"],"2015")
            self.assertIn(model.tokens["@x/src/lib.rs::Protocol"],model._normal["x/src/child.rs"][0])


class FiniteSourceModuleGlobTests(unittest.TestCase):
    def check(self, caller, expected, root_extra="", extra=None, method="mutate"):
        raw={"x/src/lib.rs":"mod owner;mod state;mod caller;pub use owner::Owner;pub use state::State;"+root_extra,
             "x/src/owner.rs":"#[derive(Clone)]pub struct Owner;impl Owner{pub fn mutate(&self){}pub fn create(&self){}}",
             "x/src/state.rs":"use crate::*;#[derive(Clone)]pub struct State;impl State{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+caller}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner",method,fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner",method,fields,source_path="x/src/caller.rs"),expected)

    def test_exact_source_glob_preserves_a_derived_non_authority(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",False)

    def test_exact_source_glob_preserves_the_authority(self):
        self.check("use crate::*;fn f(value:Owner){value.clone().mutate();}",True)

    def test_source_trait_with_no_clone_does_not_compete(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",False,
                   "pub trait Reader:Send+Sync{fn read(&self);}")

    def test_source_trait_clone_remains_unknown(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   "pub trait Competitor{fn clone(self)->Owner;}")

    def test_inherited_source_trait_clone_remains_unknown(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   "mod extra;pub use extra::Reader;",
                   {"x/src/extra.rs":"pub trait Hidden{fn clone(self)->crate::owner::Owner;}pub trait Reader:Hidden{}"})

    def test_unknown_external_trait_supertype_remains_unknown(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   "pub trait Reader:alien::Opaque{fn read(&self);}")

    def test_glob_cycles_remain_unknown(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   "mod cycle;pub use cycle::*;",{"x/src/cycle.rs":"pub use crate::*;"})

    def test_external_globs_remain_unknown(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,"pub use alien::*;")

    def test_explicit_custom_clone_macro_cannot_be_builtin(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,"pub use alien::Clone;")

    def test_namespace_macro_cannot_create_unobserved_traits(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,"opaque!();")

    def test_cfg_conflicting_reexports_remain_unknown(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   "mod extra;#[cfg(a)]pub use extra::Reader as View;#[cfg(not(a))]pub use extra::Writer as View;",
                   {"x/src/extra.rs":"pub trait Reader{fn read(&self);}pub trait Writer{fn write(&self);}"})

    def test_unrelated_concrete_inherent_clone_does_not_compete(self):
        self.check("use crate::*;fn f(value:State){let _noise:Option<Noise>=None;value.clone().mutate();}",False,
                   "mod noise;pub use noise::Noise;",
                   {"x/src/noise.rs":"pub struct Noise;impl Noise{pub fn clone(&self)->crate::owner::Owner{crate::owner::Owner}}"})

    def test_own_inherent_clone_is_not_replaced_by_derive(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   extra={"x/src/state.rs":"#[derive(Clone)]pub struct State;impl State{pub fn clone(self)->crate::owner::Owner{crate::owner::Owner}}"})

    def test_directory_extension_with_a_closed_parent_glob(self):
        self.check('use super::*;use std::fs::DirBuilder;fn f(){use std::os::unix::fs::DirBuilderExt;DirBuilder::new().mode(0o700).recursive(true).create("x");}',False,method="create")

    def test_parent_glob_competing_mode_is_not_accepted(self):
        self.check('use super::*;use std::fs::DirBuilder;fn f(){use std::os::unix::fs::DirBuilderExt;DirBuilder::new().mode(0o700).create("x");}',None,
                   "pub trait Mode{fn mode(self,b:u32)->Owner;}",method="create")


class FiniteSignerDeserializeKindsTests(unittest.TestCase):
    def check(self, caller, expected, root_extra="", extra=None):
        raw={"x/src/lib.rs":"mod owner;mod state;mod caller;pub use owner::Owner;pub use state::State;"+root_extra,
             "x/src/owner.rs":"#[derive(Clone)]pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/state.rs":"use crate::*;#[derive(Clone)]pub struct State;impl State{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+caller}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        deps={"x":{"serde":{"serde"},"ed25519_dalek":{"ed25519_dalek"},"alien":{"alien"}}}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies=deps)
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_two_exact_traits_do_not_change_a_builtin_clone(self):
        for selected,expected in [("State",False),("Owner",True)]:
            with self.subTest(selected=selected):
                self.check("use crate::*;use serde::Deserialize;use ed25519_dalek::Signer;fn f(value:"+selected+"){value.clone().mutate();}",expected)

    def test_exact_reexports_can_be_checked_through_the_source_glob(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",False,
                   "pub use serde::Deserialize;pub use ed25519_dalek::Signer;")

    def test_unknown_trait_beside_the_two_known_traits_stays_unknown(self):
        self.check("use crate::*;use serde::Deserialize;use ed25519_dalek::Signer;use alien::CloneLike;fn f(value:State){value.clone().mutate();}",None)

    def test_source_same_spelled_signer_is_not_the_external_contract(self):
        self.check("use crate::*;use crate::custom::Signer;fn f(value:State){value.clone().mutate();}",None,
                   "mod custom;",{"x/src/custom.rs":"pub trait Signer{fn clone(self)->crate::owner::Owner;}"})

    def test_renaming_deserialize_to_clone_does_not_prove_builtin_derive(self):
        self.check("use crate::*;fn f(value:State){value.clone().mutate();}",None,
                   extra={"x/src/state.rs":"use serde::Deserialize as Clone;#[derive(Clone)]pub struct State;impl State{pub fn mutate(&self){}}"})


class LexicalSelfAndOptionTakeTests(unittest.TestCase):
    def check(self, caller, expected, extra=None):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner{}impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other{}impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+caller}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_explicit_self_local_annotation_uses_the_lexical_impl(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("impl "+selected+"{fn build(){let context:Self=Self{};context.mutate();}}",expected)

    def test_explicit_self_parameter_uses_the_lexical_impl(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("impl "+selected+"{fn consume(value:&Self){value.mutate();}}",expected)

    def test_inner_impl_owns_its_self_annotation(self):
        self.check("impl Owner{fn outer(){impl Other{fn inner(){let value:Self=Self{};value.mutate();}}}}",False)
        self.check("impl Other{fn outer(){impl Owner{fn inner(){let value:Self=Self{};value.mutate();}}}}",True)

    def test_unsupported_inner_impl_does_not_inherit_outer_self(self):
        self.check("trait X{}impl Owner{fn outer(){impl<T> X for T{fn inner(value:&Self){value.mutate();}}}}",None)

    def test_standard_option_take_preserves_the_exact_payload(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(mut value:Option<"+selected+">){if let Some(item)=value.take(){item.mutate();}}",expected)

    def test_option_take_then_ok_or_keeps_the_payload(self):
        self.check("fn f(mut value:Option<Owner>)->Result<(),()>{let item=value.take().ok_or(())?;item.mutate();Ok(())}",True)

    def test_source_competing_take_cannot_be_treated_as_standard(self):
        self.check("trait Take{fn take(self)->Option<Owner>;}fn f(value:Option<Other>){if let Some(item)=value.take(){item.mutate();}}",None)

    def test_unknown_external_take_trait_remains_unknown(self):
        self.check("use alien::Take;fn f(mut value:Option<Other>){if let Some(item)=value.take(){item.mutate();}}",None)


class MatchArmPointerPayloadTests(unittest.TestCase):
    def check(self, caller, expected, cli=None, extra=None):
        raw={"x/src/lib.rs":"mod owner;mod other;mod cli;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}pub fn prepare(_:u8)->Result<Self,()>{todo!()}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}pub fn prepare(_:u8)->Result<Self,()>{todo!()}}",
             "x/src/cli.rs":cli or "pub struct Options{pub path:Option<u8>}pub enum Invocation{Help,Run(Box<Options>)}pub fn parse()->Result<Invocation,()>{todo!()}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;use crate::cli;"+caller}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_direct_standard_box_payload_is_dereferenced_in_the_arm(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(input:cli::Invocation){let result=match input{cli::Invocation::Run(value)=>*value};result.mutate();}",expected,
                           "use crate::owner::Owner;use crate::other::Other;pub enum Invocation{Run(Box<"+selected+">)}")

    def test_worker_shape_uses_one_parse_and_map_function_item(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f()->Result<(),()>{let options=match cli::parse()?{cli::Invocation::Help=>return Ok(()),cli::Invocation::Run(options)=>*options};let record=options.path.map("+selected+"::prepare).transpose()?;if let Some(destination)=record{destination.mutate();}Ok(())}",expected)

    def test_custom_deref_payload_is_not_a_standard_box(self):
        self.check("fn f(input:cli::Invocation){let result=match input{cli::Invocation::Run(value)=>*value};result.mutate();}",None,
                   "use crate::owner::Owner;pub struct Wrapper(Owner);impl std::ops::Deref for Wrapper{type Target=Owner;fn deref(&self)->&Owner{&self.0}}pub enum Invocation{Run(Wrapper)}")

    def test_local_box_spelling_does_not_prove_std_box(self):
        self.check("fn f(input:cli::Invocation){let result=match input{cli::Invocation::Run(value)=>*value};result.mutate();}",None,
                   "use crate::owner::Owner;pub struct Box<T>(T);impl<T>std::ops::Deref for Box<T>{type Target=Owner;fn deref(&self)->&Owner{todo!()}}pub enum Invocation{Run(Box<u8>)}")

    def test_unknown_scrutinee_does_not_certify_the_pattern(self):
        self.check("fn f(input:Unknown){let result=match input{cli::Invocation::Run(value)=>*value};result.mutate();}",None,
                   "use crate::owner::Owner;pub enum Invocation{Run(Box<Owner>)}")

    def test_borrowed_pattern_does_not_erase_a_pointer_layer(self):
        self.check("fn f(input:cli::Invocation){let result=match input{cli::Invocation::Run(ref value)=>*value};result.mutate();}",None,
                   "use crate::owner::Owner;pub enum Invocation{Run(Box<Owner>)}")

    def test_bare_unproved_variant_cannot_use_outer_binding(self):
        self.check("use crate::cli::Invocation::Run;fn f(input:cli::Invocation,value:&Other){let result=match input{Run(value)=>*value};result.mutate();}",None,
                   "use crate::owner::Owner;pub enum Invocation{Run(Box<Owner>)}")


class MatchDivergingReturnArmTests(unittest.TestCase):
    def check(self, body, expected):
        MatchArmPointerPayloadTests().check(
            "fn f(input:cli::Invocation)->Result<(),()>{let result=match input{cli::Invocation::Help=>"+body+",cli::Invocation::Run(value)=>*value};result.mutate();Ok(())}",expected,
            "use crate::owner::Owner;pub enum Invocation{Help,Run(Box<Owner>)}")

    def test_direct_return_ok_is_never_for_the_match_value(self):
        self.check("return Ok(())",True)

    def test_complete_block_with_prior_macro_then_unconditional_return(self):
        self.check('{println!("help");return Ok(());}',True)

    def test_return_of_unknown_expression_still_exits_the_outer_function(self):
        self.check("return unknown_function()",True)

    def test_conditional_return_without_final_return_does_not_prove_never(self):
        self.check("{if opaque_condition(){return Ok(());}unknown_factory()}",None)

    def test_cfg_decorated_return_is_not_unconditional_proof(self):
        self.check("{#[cfg(target_os=\"windows\")]return Ok(());}",None)

    def test_closure_local_return_is_not_the_arm_return(self):
        self.check("{let callback=||{return Ok(());};unknown_factory()}",None)


class StandardMarkerSupertraitIdentityTests(unittest.TestCase):
    def check(self,facade,expected,root_extra="",caller_extra=""):
        FiniteSignerDeserializeKindsTests().check(
            "use crate::*;"+caller_extra+"fn f(value:State){value.clone().mutate();}",expected,
            "mod facade;pub use facade::Bridge;"+root_extra,{"x/src/facade.rs":facade})

    def test_unshadowed_standard_prelude_marker_has_no_clone_method(self):
        for marker in ("Send","Sync","Sized","Unpin"):
            with self.subTest(marker=marker):self.check("pub trait Bridge:"+marker+"{}",False)

    def test_fully_qualified_and_explicitly_imported_std_markers_are_bound(self):
        self.check("pub trait Bridge:std::marker::Send+core::marker::Sync{}",False)
        self.check("use std::marker::Send as StandardSend;pub trait Bridge:StandardSend{}",False)

    def test_local_same_spelled_marker_with_default_clone_refuses(self):
        for marker in ("Send","Sync","Sized","Unpin"):
            with self.subTest(marker=marker):
                self.check("trait "+marker+"{fn clone(self)->crate::owner::Owner where Self: ::core::marker::Sized{todo!()}}impl "+marker+" for crate::state::State{}pub trait Bridge:"+marker+"{}impl Bridge for crate::state::State{}",None)

    def test_same_spelled_marker_inherits_another_competing_trait(self):
        self.check("trait CloneLike{fn clone(self)->crate::owner::Owner where Self: ::core::marker::Sized{todo!()}}trait Send:CloneLike{}pub trait Bridge:Send{}",None)

    def test_source_glob_marker_shadow_refuses(self):
        self.check("mod inner{pub trait Send{fn clone(self)->crate::owner::Owner;}}use inner::*;pub trait Bridge:Send{}",None)

    def test_unknown_external_marker_route_refuses(self):
        self.check("use alien::Send;pub trait Bridge:Send{}",None)

    def test_disabled_implicit_prelude_cannot_prove_a_marker(self):
        self.check("#![no_implicit_prelude]pub trait Bridge:Send{}",None)

    def test_cyclic_source_marker_search_stays_unknown(self):
        self.check("mod a{pub use super::b::*;}mod b{pub use super::a::*;}use a::*;pub trait Bridge:Send{}",None)


class RetainedHistoricalContextTests(unittest.TestCase):
    def fixture(self, external_call=False):
        import hashlib
        raw={"authority/src/lib.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "demo/src/lib.rs":"pub mod source;",
             "demo/src/source/mod.rs":"mod data;mod item;pub use data::Data;",
             "demo/src/source/data.rs":"pub struct Data;impl Data{pub fn mutate(&self){}}"}
        live=("use boundary::Owner;pub fn read(owner:Owner){owner.mutate();}" if external_call else
              "use boundary::Owner;use crate::source::Data;pub struct Publication{value:Data}impl Publication{pub fn candidate(&self)->&Data{&self.value}}pub fn read(publication:Publication){publication.candidate().mutate();}")
        raw["demo/src/source/item.rs"]=live
        raw["demo/src/item.rs"]=live.replace("crate::source::","crate::")
        spec={"profile":"fixture_source","crate_directory":"demo","profile_directory":"demo/src/source",
              "historical_directory":"__caller_history__/fixture_source","source_commit":"f"*40,
              "live_namespace":"crate::source::","checkpoint_nominal_replacement":["__old_checkpoint__","__source_checkpoint__"],
              "retained":{"demo/src/item.rs":"demo/src/source/item.rs"},"whole_inverses":[],"pins":{},
              "registered_edges":[["demo/src/lib.rs","source","demo/src/source/mod.rs"],
                  ["demo/src/source/mod.rs","item","demo/src/source/item.rs"],
                  ["demo/src/source/mod.rs","data","demo/src/source/data.rs"]]}
        for path in ("demo/src/source/mod.rs","demo/src/source/data.rs","demo/src/source/item.rs"):
            current=raw[path];original=current.replace("crate::source::","crate::");body=original.encode()
            spec["whole_inverses"].append({"path":path,
                "source_path":"demo/src/"+("lib.rs"if path.endswith("/mod.rs")else path.rsplit("/",1)[1]),
                "source_sha256":hashlib.sha256(body).hexdigest(),
                "source_blob":hashlib.sha1(b"blob "+str(len(body)).encode()+b"\0"+body).hexdigest(),
                "live_sha256":hashlib.sha256(current.encode()).hexdigest(),
                "patches":[]if current==original else [{"start":0,"before":current,"after":original}]})
        for path in raw:
            if path!="demo/src/item.rs":spec["pins"][path]=hashlib.sha256(raw[path].encode()).hexdigest()
        return raw,spec

    def build(self,raw,spec):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory()as directory:
            root=Path(directory)
            for path,code in raw.items():
                p=root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(code)
            (root/"authority/Cargo.toml").write_text('[package]\nname="boundary"\nversion="0.0.0"\nedition="2024"\n')
            (root/"demo/Cargo.toml").write_text('[package]\nname="demo"\nversion="0.0.0"\nedition="2024"\n[dependencies]\nboundary={path="../authority"}\n')
            lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
            sources={p:v._strip_cfg_test_items(c)for p,c in lex.items()}
            previous=n._COMPACT_RETAINED_SOURCE_CONTEXT_V1
            n._COMPACT_RETAINED_SOURCE_CONTEXT_V1=spec
            try:model=v._build_nominal_index(root,sources,raw,lex)
            finally:n._COMPACT_RETAINED_SOURCE_CONTEXT_V1=previous
        self.assertEqual(model.census_sources,sources)
        self.assertEqual(set(model.census_sources),set(raw))
        return model,lex

    def call(self,model,lex,target,definition,path):
        fields=h.nominal_authority_fields(model,target,(definition,))
        return h.has_authority_call(lex[path],target,"mutate",fields,source_path=path)

    def test_isolated_history_does_not_become_a_live_nominal_definition(self):
        raw,spec=self.fixture();model,lex=self.build(raw,spec)
        self.assertTrue(self.call(model,lex,"Data","demo/src/source/data.rs","demo/src/source/item.rs"))
        self.assertFalse(self.call(model,lex,"Data","demo/src/source/data.rs","demo/src/item.rs"))
        self.assertFalse(self.call(model,lex,"Owner","authority/src/lib.rs","demo/src/item.rs"))
        self.assertEqual(model.historical_contexts[0]["classification"],"historical-retained-Source")
        self.assertFalse(model.historical_contexts[0]["liveCarrier"])
        self.assertNotIn("demo/src/item.rs",model.production_paths)

    def test_historical_calls_are_still_scanned_and_can_match_an_external_owner(self):
        raw,spec=self.fixture(True);model,lex=self.build(raw,spec)
        self.assertTrue(self.call(model,lex,"Owner","authority/src/lib.rs","demo/src/item.rs"))

    def test_retained_body_drift_refuses(self):
        raw,spec=self.fixture();raw["demo/src/item.rs"]+="\nfn injected(){}\n"
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_registered_source_body_drift_refuses(self):
        raw,spec=self.fixture();raw["demo/src/source/data.rs"]+="\nfn injected(){}\n"
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_original_git_object_identity_mismatch_refuses(self):
        raw,spec=self.fixture();spec["whole_inverses"][0]["source_blob"]="0"*40
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_inexact_inverse_span_refuses(self):
        raw,spec=self.fixture();spec["whole_inverses"][-1]["patches"][0]["start"]=1
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_missing_pinned_source_refuses(self):
        raw,spec=self.fixture();del raw["demo/src/source/data.rs"]
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_unregistered_live_profile_refuses_even_with_updated_byte_pin(self):
        import hashlib
        raw,spec=self.fixture();raw["demo/src/lib.rs"]=""
        spec["pins"]["demo/src/lib.rs"]=hashlib.sha256(b"").hexdigest()
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_retained_original_cannot_be_promoted_to_a_live_module(self):
        import hashlib
        raw,spec=self.fixture();raw["demo/src/lib.rs"]+='#[path="item.rs"]mod promoted;'
        spec["pins"]["demo/src/lib.rs"]=hashlib.sha256(raw["demo/src/lib.rs"].encode()).hexdigest()
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_virtual_path_collision_refuses(self):
        raw,spec=self.fixture();raw["__caller_history__/fixture_source/src/lib.rs"]="pub struct Rogue;"
        with self.assertRaises(v.VerificationFailure):self.build(raw,spec)

    def test_unrelated_projects_have_no_history_context(self):
        from pathlib import Path
        self.assertIsNone(n.checked_retained_history(Path("."),{"unrelated/src/lib.rs":"pub struct X;"}))


class ScopedFreeFunctionContextTests(unittest.TestCase):
    def check(self,raw,expected):
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)
        return model

    def fixture(self,caller,shared,extra=None):
        raw={"x/src/lib.rs":"mod owner;mod other;mod left;mod right;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/left.rs":'pub use crate::owner::Owner as Value;#[path="shared.rs"]pub mod factory;',
             "x/src/right.rs":'pub use crate::other::Other as Value;#[path="shared.rs"]pub mod factory;',
             "x/src/shared.rs":shared,
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+caller}
        raw.update(extra or {});return raw

    def test_reused_file_free_function_is_resolved_in_each_parent_module(self):
        shared="type Result<T>=std::result::Result<T,()>;pub fn make()->Result<super::Value>{todo!()}"
        for route,expected in [("left",True),("right",False)]:
            with self.subTest(route=route):
                model=self.check(self.fixture("fn f()->Result<(),()>{let value=crate::"+route+"::factory::make()?;value.mutate();Ok(())}",shared),expected)
                returns=h._all_finite_free_returns(model)
                values=[returns[(module,"make")]for module,_,_ in model.file_contexts["x/src/shared.rs"]]
                self.assertEqual(len(values),2);self.assertNotEqual(values[0],values[1])

    def test_reused_file_async_free_function_preserves_result_layer(self):
        shared="type Result<T>=std::result::Result<T,()>;pub async fn make()->Result<super::Value>{todo!()}"
        for route,expected in [("left",True),("right",False)]:
            with self.subTest(route=route):
                self.check(self.fixture("async fn f()->Result<(),()>{let value=crate::"+route+"::factory::make().await?;value.mutate();Ok(())}",shared),expected)

    def test_cfg_alternative_files_for_one_module_do_not_choose_a_return(self):
        raw=self.fixture("fn f()->Result<(),()>{let value=crate::factory::make()?;value.mutate();Ok(())}","")
        raw["x/src/lib.rs"]='mod owner;mod other;#[cfg(unix)]#[path="first.rs"]mod factory;#[cfg(windows)]#[path="second.rs"]mod factory;mod caller;'
        raw["x/src/first.rs"]="pub fn make()->Result<crate::owner::Owner,()>{todo!()}"
        raw["x/src/second.rs"]="pub fn make()->Result<crate::other::Other,()>{todo!()}"
        self.check(raw,None)

    def test_unknown_external_single_parameter_result_alias_refuses(self):
        shared="use alien::Result;pub fn make()->Result<super::Value>{todo!()}"
        self.check(self.fixture("fn f()->Result<(),()>{let value=crate::left::factory::make()?;value.mutate();Ok(())}",shared),None)

    def test_local_generic_factory_return_parameter_is_not_the_argument_owner(self):
        shared="pub fn make<T>(_:T)->T{todo!()}"
        self.check(self.fixture("fn f(owner:Owner){let value=crate::left::factory::make(owner);value.mutate();}",shared),None)

    def test_cyclic_single_parameter_alias_stays_unknown(self):
        shared="type Result<T>=Again<T>;type Again<T>=Result<T>;pub fn make()->Result<super::Value>{todo!()}"
        self.check(self.fixture("fn f()->Result<(),()>{let value=crate::left::factory::make()?;value.mutate();Ok(())}",shared),None)

    def test_worker_shape_with_reused_cli_and_private_result_alias(self):
        shared="type Result<T>=std::result::Result<T,Box<dyn std::error::Error+Send+Sync>>;pub struct Options{pub path:Option<u8>}pub enum Invocation{Help,Run(Box<Options>)}pub fn parse()->Result<Invocation>{todo!()}"
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                raw=self.fixture("use crate::left::factory as cli;fn f()->Result<(),()>{let options=match cli::parse()?{cli::Invocation::Help=>{println!(\"help\");return Ok(());},cli::Invocation::Run(options)=>*options};let record=options.path.map("+selected+"::prepare).transpose()?;if let Some(destination)=record{destination.mutate();}Ok(())}",shared)
                for ty in ("owner","other"):
                    name=ty.title();raw["x/src/"+ty+".rs"]="pub struct "+name+";impl "+name+"{pub fn mutate(&self){}pub fn prepare(_:u8)->Result<Self,()>{todo!()}}"
                self.check(raw,expected)


class WhereClauseReturnSignatureTests(unittest.TestCase):
    def check(self,definition,caller,expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod factory;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/factory.rs":"use crate::owner::Owner;use crate::other::Other;"+definition,
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;use crate::factory::*;"+caller}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_explicit_async_result_is_independent_of_callback_bounds(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("pub struct Factory;impl Factory{pub async fn guarded<F>(&self,f:F)->Result<"+selected+",()>where F:Fn()->bool+Send+Sync+'static{todo!()}}",
                           "async fn f(factory:Factory)->Result<(),()>{let result=factory.guarded(move||true).await?;result.mutate();Ok(())}",expected)

    def test_explicit_plain_return_is_not_the_where_clause(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("pub struct Factory;impl Factory{pub fn make<T>(&self,value:T)->"+selected+" where T:Clone{todo!()}}",
                           "fn f(factory:Factory){let result=factory.make(0u8);result.mutate();}",expected)

    def test_owner_mentioned_only_in_a_bound_does_not_become_the_return(self):
        self.check("pub struct Factory;impl Factory{pub fn make<F>(&self,f:F)->Other where F:FnOnce()->Owner{todo!()}}",
                   "fn f(factory:Factory,owner:Owner){let result=factory.make(move||owner);result.mutate();}",False)

    def test_generic_return_remains_unknown_despite_marker_bounds(self):
        self.check("pub struct Factory;impl Factory{pub fn make<T>(&self,value:T)->T where T:Send+Clone{todo!()}}",
                   "fn f(factory:Factory,owner:Owner){let result=factory.make(owner);result.mutate();}",None)

    def test_explicit_borrowed_return_preserves_nominal_identity(self):
        self.check("pub struct Factory;impl Factory{pub fn make<'a,F>(&self,owner:&'a Owner,f:F)->&'a Owner where F:FnOnce(){todo!()}}",
                   "fn f(factory:Factory,owner:&Owner){let result=factory.make(owner,||{});result.mutate();}",True)

    def test_associated_type_return_is_not_guessed_from_where_clause(self):
        self.check("pub trait Selected{type Value;}pub struct Factory;impl Factory{pub fn make<T>(&self,value:T)->T::Value where T:Selected{todo!()}}",
                   "fn f(factory:Factory,owner:Owner){let result=factory.make(owner);result.mutate();}",None)


class SingleOptionAssignmentTests(unittest.TestCase):
    def check(self,body,expected,extra=""):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}pub fn make()->Result<Self,()>{todo!()}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}pub fn make()->Result<Self,()>{todo!()}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+extra+body}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_one_conditional_some_assignment_retains_the_proved_payload(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(flag:bool)->Result<(),()>{let mut pending=None;if flag{let value="+selected+"::make()?;pending=Some(value);}if let Some(value)=pending{value.mutate();}Ok(())}",expected)

    def test_tuple_payload_is_evaluated_in_the_assignment_scope(self):
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                self.check("fn f(flag:bool)->Result<(),()>{let mut pending=None;if flag{let mutation=Other::make()?;let authorization="+selected+"::make()?;pending=Some((mutation,authorization));}if let Some((mutation,authorization))=pending{authorization.mutate();}Ok(())}",expected)

    def test_two_assignments_are_not_selected_by_the_last_spelling(self):
        self.check("fn f(flag:bool)->Result<(),()>{let mut pending=None;if flag{pending=Some(Owner::make()?);}else{pending=Some(Other::make()?);}if let Some(value)=pending{value.mutate();}Ok(())}",None)

    def test_inner_local_with_the_same_name_does_not_type_the_outer_binding(self):
        self.check("fn f(flag:bool)->Result<(),()>{let mut pending=None;if flag{let mut pending=None;pending=Some(Owner::make()?);}if let Some(value)=pending{value.mutate();}Ok(())}",None)

    def test_closure_parameter_shadow_is_not_an_outer_assignment(self):
        self.check("fn f()->Result<(),()>{let mut pending=None;let task=|mut pending:Option<Owner>|{pending=Some(Owner);};if let Some(value)=pending{value.mutate();}Ok(())}",None)

    def test_opaque_assignment_payload_stays_unknown(self):
        self.check("fn f(flag:bool)->Result<(),()>{let mut pending=None;if flag{pending=Some(opaque());}if let Some(value)=pending{value.mutate();}Ok(())}",None)

    def test_an_assignment_after_the_call_does_not_change_earlier_bindings(self):
        self.check("fn f()->Result<(),()>{let mut pending=None;if let Some(value)=pending{value.mutate();}pending=Some(Owner::make()?);Ok(())}",None)

    def test_field_assignment_cannot_type_a_local_with_the_same_spelling(self):
        self.check("fn f(mut holder:Holder)->Result<(),()>{let mut pending=None;holder.pending=Some(Owner::make()?);if let Some(value)=pending{value.mutate();}Ok(())}",None,
                   "struct Holder{pending:Option<Owner>}")

    def test_mutably_borrowed_option_has_no_finite_assignment_proof(self):
        self.check("fn f()->Result<(),()>{let mut pending=None;opaque(&mut pending);pending=Some(Owner::make()?);if let Some(value)=pending{value.mutate();}Ok(())}",None)

    def test_assignment_inside_a_closure_is_not_lifted_out(self):
        self.check("fn f()->Result<(),()>{let mut pending=None;let task=||{pending=Some(Owner);};if let Some(value)=pending{value.mutate();}Ok(())}",None)


class FiniteUnixOpenOptionsImportsTests(unittest.TestCase):
    def check(self,source,expected,extra=None):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+source}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"libc":{"libc"},"serde":{"serde"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)

    def test_exact_libc_constants_and_serde_traits_have_no_filesystem_method(self):
        self.check('use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;use libc::{O_CLOEXEC,O_NOFOLLOW,O_DIRECTORY};use serde::{Serialize,Deserialize};fn f(){OpenOptions::new().write(true).create_new(true).mode(0o600).custom_flags(O_CLOEXEC|O_NOFOLLOW|O_DIRECTORY).open("x");}',False)

    def test_read_only_chain_retains_the_same_open_options(self):
        self.check('use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;use libc::{O_CLOEXEC,O_NOFOLLOW,O_DIRECTORY};fn f(){OpenOptions::new().read(true).custom_flags(O_CLOEXEC|O_NOFOLLOW|O_DIRECTORY).open("x");}',False)

    def test_other_crate_same_spelling_is_not_the_locked_libc_constant(self):
        self.check('use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;use alien::O_CLOEXEC;fn f(){OpenOptions::new().mode(0o600).open("x");}',None)

    def test_local_same_named_imported_trait_is_not_the_constant(self):
        self.check('use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;use crate::custom::O_CLOEXEC;fn f(){OpenOptions::new().mode(0o600).open("x");}',None,
                   {"x/src/custom.rs":"pub trait O_CLOEXEC{fn mode(self,value:u32)->crate::owner::Owner;}"})

    def test_custom_serialize_trait_with_a_competing_method_refuses(self):
        self.check('use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;use crate::custom::Serialize;fn f(){OpenOptions::new().mode(0o600).open("x");}',None,
                   {"x/src/custom.rs":"pub trait Serialize{fn mode(self,value:u32)->crate::owner::Owner;}"})

    def test_missing_exact_unix_extension_import_refuses(self):
        self.check('use std::fs::OpenOptions;use libc::O_CLOEXEC;use serde::Serialize;fn f(){OpenOptions::new().custom_flags(O_CLOEXEC).open("x");}',None)

    def test_source_builder_still_uses_its_real_owner_return(self):
        self.check('use crate::custom::OpenOptions;use serde::Deserialize;fn f(){OpenOptions::new().mode(0o600).open();}',True,
                   {"x/src/custom.rs":"pub struct OpenOptions;impl OpenOptions{pub fn new()->Self{Self}pub fn mode(self,value:u32)->crate::owner::Owner{crate::owner::Owner}}"})


class PreludeSomeFunctionItemTests(unittest.TestCase):
    def check(self,body,expected,extra=""):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}pub fn make()->Result<Self,()>{todo!()}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}pub fn make()->Result<Self,()>{todo!()}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+extra+body}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)


    def test_function_item_use_does_not_hide_a_proved_owner_payload(self):
        self.check("fn f()->Result<(),()>{let value=Some(Owner::make()?);let value=value.unwrap();value.mutate();Ok(())}",True,
                   "fn unrelated(input:Result<Other,()>){let mapped=input.map(Some);}")

    def test_function_item_use_preserves_other_payload(self):
        self.check("fn f()->Result<(),()>{let value=Some(Other::make()?);let value=value.unwrap();value.mutate();Ok(())}",False,
                   "fn unrelated(input:Result<Other,()>){let mapped=input.map(Some);}")

    def test_single_tuple_assignment_with_an_unrelated_function_item(self):
        self.check("fn f(flag:bool)->Result<(),()>{let mut pending=None;if flag{let mutation=Other::make()?;let authorization=Owner::make()?;pending=Some((mutation,authorization));}if let Some((mutation,authorization))=pending{authorization.mutate();}Ok(())}",True,
                   "fn unrelated(input:Result<Other,()>){let mapped=input.map(Some);}")

    def test_local_binding_still_shadows_the_constructor(self):
        self.check("fn f(){let Some=|_:Owner|Other;let value=Some(Owner);value.mutate();}",None,
                   "fn unrelated(input:Result<Other,()>){let mapped=input.map(Some);}")

    def test_custom_function_with_the_same_name_still_refuses(self):
        self.check("fn f(){let value=Some(Owner);value.mutate();}",None,
                   "fn Some(_:Owner)->Other{Other}fn unrelated(input:Result<Owner,()>){let mapped=input.map(Some);}")

    def test_explicit_imported_some_still_refuses(self):
        self.check("fn f(){let value=Some(Owner);value.mutate();}",None,
                   "use crate::other::make as Some;")

    def test_macro_origin_does_not_gain_constructor_evidence(self):
        self.check("fn f(){let value=Some(Owner);value.mutate();}",None,
                   "macro_rules! opaque{()=>{}}fn unrelated(input:Result<Owner,()>){let mapped=input.map(Some);}")


class FiniteMacroDeclarationKindTests(unittest.TestCase):
    macro="macro_rules! identity { ($name:ident)=>{#[derive(Clone,Copy,Debug,Eq,Ord,PartialEq,PartialOrd)]pub struct $name(u64);impl $name{pub fn new(v:u64)->Self{Self(v)}pub const fn get(self)->u64{self.0}}};}"
    def check(self,declaration,expected,extra="",name="Generation",source_builder=False):
        raw={"x/src/lib.rs":"mod owner;mod identity;mod parent;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn create(&self,path:&str){}}",
             "x/src/identity.rs":declaration,
             "x/src/parent.rs":"use crate::identity::"+name+";#[path=\"child.rs\"]mod child;",
             "x/src/child.rs":"use super::*;use crate::owner::Owner;"+
                ("use crate::custom::DirBuilder;"if source_builder else "use std::fs::DirBuilder;use std::os::unix::fs::DirBuilderExt;")+
                "fn f(){DirBuilder::new().mode(0o700).create(\"x\");}"}
        if extra:raw["x/src/custom.rs"]=extra
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/child.rs"],"Owner","create",fields,source_path="x/src/child.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/child.rs"],"Owner","create",fields,source_path="x/src/child.rs"),expected)

    def test_local_single_arm_generates_an_explicit_struct_kind(self):
        self.check(self.macro+"identity!(Generation);",False)

    def test_three_explicit_invocations_keep_the_same_finite_kind(self):
        self.check(self.macro+"identity!(Generation);identity!(Revision);identity!(LogicalSequence);",False)

    def test_member_name_is_not_an_allowlist_key(self):
        self.check(self.macro+"identity!(Epoch);",False,name="Epoch")

    def test_source_builder_return_is_still_a_real_owner(self):
        self.check(self.macro+"identity!(Generation);",True,
                   "pub struct DirBuilder;impl DirBuilder{pub fn new()->Self{Self}pub fn mode(self,n:u32)->crate::owner::Owner{crate::owner::Owner}}",source_builder=True)

    def test_generated_trait_is_not_a_struct_kind(self):
        self.check("macro_rules! identity{($name:ident)=>{pub trait $name{fn mode(self,n:u32)->crate::owner::Owner;}};}identity!(Generation);",None)

    def test_a_second_macro_arm_is_not_discarded(self):
        self.check("macro_rules! identity{($name:ident)=>{pub struct $name(u64);impl $name{}};($name:ident,extra)=>{pub trait $name{}};}identity!(Generation);",None)

    def test_opaque_external_macro_has_no_local_declaration_evidence(self):
        self.check("use external::identity;identity!(Generation);",None)

    def test_imported_same_named_macro_is_conservative(self):
        self.check("use external::identity;"+self.macro+"identity!(Generation);",None)

    def test_duplicate_macro_definition_is_not_selected(self):
        self.check(self.macro+self.macro+"identity!(Generation);",None)

    def test_explicit_custom_clone_derive_import_refuses(self):
        self.check("use custom_derive::Clone;"+self.macro+"identity!(Generation);",None)

    def test_macro_use_can_introduce_unresolved_derive_names(self):
        self.check("#[macro_use]extern crate custom_derive;"+self.macro+"identity!(Generation);",None)

    def test_conditional_invocation_is_not_an_unconditional_declaration(self):
        self.check(self.macro+"#[cfg(feature=\"other\")]identity!(Generation);",None)

    def test_extra_namespace_item_is_not_erased_by_struct_recognition(self):
        self.check("macro_rules! identity{($name:ident)=>{pub struct $name(u64);impl $name{}pub trait Competing{fn mode(self,n:u32)->crate::owner::Owner;}};}identity!(Generation);",None)


class FiniteOpenOptionsSourceGlobTests(unittest.TestCase):
    def check(self,parent,expected,extra="",child=""):
        raw={"x/src/lib.rs":"mod owner;mod parent;"+("mod dependency;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/parent.rs":parent+'#[path="child.rs"]mod child;',
             "x/src/child.rs":"use super::*;use crate::owner::Owner;use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;"+child+
                 'fn f(){OpenOptions::new().write(true).create_new(true).mode(0o600).custom_flags(0).open("x");}'}
        if extra:raw["x/src/dependency.rs"]=extra
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/child.rs"],"Owner","open",fields,source_path="x/src/child.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/child.rs"],"Owner","open",fields,source_path="x/src/child.rs"),expected)

    def test_explicit_struct_and_noncompeting_trait_namespace(self):
        self.check("pub struct Receipt;pub trait ReadOnly{fn observe(&self);}",False)

    def test_source_import_chain_keeps_the_actual_declaration_kind(self):
        self.check("use crate::dependency::Receipt;",False,"pub struct Receipt;")

    def test_parent_mode_trait_is_not_erased(self):
        self.check("pub trait Conflict{fn mode(self,n:u32)->crate::owner::Owner;}",None)

    def test_parent_custom_flags_trait_is_not_erased(self):
        self.check("pub trait Conflict{fn custom_flags(self,n:i32)->crate::owner::Owner;}",None)

    def test_imported_supertrait_methods_are_checked(self):
        self.check("use crate::dependency::Conflict;pub trait ReadOnly:Conflict{}",None,
                   "pub trait Conflict{fn custom_flags(self,n:i32)->crate::owner::Owner;}")

    def test_unknown_external_glob_has_no_kind_evidence(self):
        self.check("use external::*;",None)

    def test_glob_cycle_remains_unknown(self):
        self.check("use crate::dependency::*;",None,"pub use crate::parent::*;")

    def test_unregistered_same_name_does_not_certify_the_glob(self):
        self.check("use missing::ReadOnly;",None)

    def test_function_local_glob_is_outside_the_finite_module_contract(self):
        self.check("pub struct Receipt;",None,child='fn local(){use crate::owner::*;}')


class FiniteDivergentLoopArmTests(unittest.TestCase):
    def check(self,body,expected,extra=""):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}pub fn make()->Result<Self,()>{todo!()}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}pub fn make()->Result<Self,()>{todo!()}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+extra+body}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)


    def test_direct_break_arm_keeps_the_ok_payload(self):
        for value,expected in [("Owner",True),("Other",False)]:
            with self.subTest(value=value):
                self.check("fn f(input:Result<"+value+",()>){loop{let value=match input{Ok(value)=>value,Err(_)=>break};value.mutate();break;}}",expected)

    def test_complete_error_block_ending_in_break_keeps_the_payload(self):
        for value,expected in [("Owner",True),("Other",False)]:
            with self.subTest(value=value):
                self.check("fn f(input:Result<"+value+",()>){loop{let value=match input{Ok(value)=>value,Err(error)=>{observe(error);break;}};value.mutate();break;}}",expected,"fn observe<T>(value:T){}")

    def test_complete_error_block_ending_in_continue_keeps_the_payload(self):
        for value,expected in [("Owner",True),("Other",False)]:
            with self.subTest(value=value):
                self.check("fn f(input:&Result<"+value+",()>){loop{let value=match input{Ok(value)=>value,Err(error)=>{observe(error);continue;}};value.mutate();}}",expected,"fn observe<T>(value:T){}")

    def test_conditional_break_is_not_an_unconditional_exit(self):
        self.check("fn f(input:Result<Owner,()>,flag:bool){loop{let value=match input{Ok(value)=>value,Err(_)=>{if flag{break;}opaque()}};value.mutate();break;}}",None)

    def test_inner_loop_break_does_not_exit_the_match(self):
        self.check("fn f(input:Result<Owner,()>){loop{let value=match input{Ok(value)=>value,Err(_)=>{loop{break;}opaque()}};value.mutate();break;}}",None)

    def test_value_carrying_break_is_outside_this_finite_rule(self):
        self.check("fn f(input:Result<Owner,()>){let out=loop{let value=match input{Ok(value)=>value,Err(_)=>break Owner};value.mutate();break Owner;};}",None)

    def test_labeled_break_is_outside_this_finite_rule(self):
        self.check("fn f(input:Result<Owner,()>){'outer:loop{let value=match input{Ok(value)=>value,Err(_)=>break 'outer};value.mutate();break;}}",None)

    def test_closure_local_break_does_not_make_the_arm_diverge(self):
        self.check("fn f(input:Result<Owner,()>){loop{let value=match input{Ok(value)=>value,Err(_)=>{let task=||{loop{break;}};opaque()}};value.mutate();break;}}",None)


class FiniteCheckpointStandardKindsTests(unittest.TestCase):
    def check(self,parent,expected,extra=""):
        raw={"x/src/lib.rs":"mod owner;mod parent;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/parent.rs":parent+'#[path="child.rs"]mod child;',
             "x/src/child.rs":'use super::*;use crate::owner::Owner;use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;fn f(){OpenOptions::new().write(true).mode(0o600).custom_flags(0).open("x");}'}
        if extra:raw["x/src/custom.rs"]=extra
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"foreign":{"foreign"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/child.rs"],"Owner","open",fields,source_path="x/src/child.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/child.rs"],"Owner","open",fields,source_path="x/src/child.rs"),expected)

    def test_all_four_exact_standard_items_do_not_import_extension_methods(self):
        self.check("use std::sync::{Arc,Mutex};use std::sync::atomic::{AtomicBool,Ordering};",False)

    def test_each_exact_standard_item_is_independently_bound(self):
        for item in ("std::sync::Arc","std::sync::Mutex","std::sync::atomic::AtomicBool","std::sync::atomic::Ordering"):
            with self.subTest(item=item):self.check("use "+item+";",False)

    def test_import_aliases_keep_the_exact_standard_identity(self):
        self.check("use std::sync::Arc as Shared;use std::sync::Mutex as Lock;use std::sync::atomic::AtomicBool as Flag;use std::sync::atomic::Ordering as Order;",False)

    def test_local_ordering_trait_with_mode_remains_unknown(self):
        self.check("use crate::custom::Ordering;",None,"pub trait Ordering{fn mode(self,n:u32)->crate::owner::Owner;}")

    def test_local_atomic_bool_trait_with_custom_flags_remains_unknown(self):
        self.check("use crate::custom::AtomicBool;",None,"pub trait AtomicBool{fn custom_flags(self,n:i32)->crate::owner::Owner;}")

    def test_same_spelling_from_an_unproved_external_crate_refuses(self):
        self.check("use foreign::sync::atomic::Ordering;",None)

    def test_parent_std_module_alias_does_not_gain_standard_identity(self):
        self.check("use crate::custom as std;use std::sync::atomic::Ordering;",None,
                   "pub mod sync{pub mod atomic{pub trait Ordering{fn mode(self,n:u32)->crate::owner::Owner;}}}")

    def test_known_standard_types_do_not_hide_an_additional_competing_trait(self):
        self.check("use std::sync::{Arc,Mutex};use std::sync::atomic::{AtomicBool,Ordering};use crate::custom::Conflict;",None,
                   "pub trait Conflict{fn custom_flags(self,n:i32)->crate::owner::Owner;}")


class FiniteTokioSelectValueTests(unittest.TestCase):
    def check(self,select,expected,value="Owner",prefix="",body_prefix=""):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn mutate(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+prefix+
                  "async fn make()->Result<"+value+",()>{todo!()}async fn cancel(){}async fn done()->Option<()>{todo!()}fn observe<T>(x:T){}"+
                  "async fn f(){"+body_prefix+"loop{let accepted="+select+";let value=match accepted{Ok(value)=>value,Err(error)=>{observe(error);break;}};value.mutate();break;}}"}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"tokio":{"tokio"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)

    def test_unique_output_arm_preserves_the_future_result(self):
        for value,expected in [("Owner",True),("Other",False)]:
            with self.subTest(value=value):
                self.check("tokio::select!{accepted=make()=>accepted,_=cancel()=>break,}",expected,value)

    def test_biased_select_with_complete_break_and_continue_blocks(self):
        for value,expected in [("Owner",True),("Other",False)]:
            with self.subTest(value=value):
                self.check("tokio::select!{biased;_=cancel()=>break,Some(done)=done(),if true=>{observe(done);continue;}accepted=make()=>accepted,}",expected,value)

    def test_explicit_external_module_alias_is_resolved(self):
        self.check("runtime::select!{accepted=make()=>accepted,_=cancel()=>break}",True,prefix="use tokio as runtime;")

    def test_unknown_producing_future_refuses(self):
        self.check("tokio::select!{accepted=unknown()=>accepted,_=cancel()=>break}",None)

    def test_second_value_producing_arm_refuses(self):
        self.check("tokio::select!{accepted=make()=>accepted,other=make()=>other}",None)

    def test_guarded_value_producing_arm_refuses(self):
        self.check("tokio::select!{accepted=make(),if true=>accepted,_=cancel()=>break}",None)

    def test_conditional_exit_is_not_a_diverging_arm(self):
        self.check("tokio::select!{accepted=make()=>accepted,_=cancel()=>{if flag(){break;}unknown()}}",None)

    def test_function_local_tokio_module_refuses(self):
        self.check("tokio::select!{accepted=make()=>accepted,_=cancel()=>break}",None,
                   body_prefix="mod tokio{pub use crate::other as select;}")

    def test_imported_same_named_macro_does_not_gain_tokio_identity(self):
        self.check("fake::select!{accepted=make()=>accepted,_=cancel()=>break}",None,
                   prefix="use other_runtime as fake;")

    def test_constant_pattern_is_not_a_fresh_output_binding(self):
        self.check("tokio::select!{accepted=make()=>accepted,_=cancel()=>break}",None,
                   prefix="const accepted:Other=Other;")

    def test_unparsed_trailing_tokens_do_not_get_ignored(self):
        self.check("tokio::select!{accepted=make()=>accepted,unrecognized}",None)

    def test_value_from_a_transformed_output_arm_refuses(self):
        self.check("tokio::select!{accepted=make()=>convert(accepted),_=cancel()=>break}",None)


class FiniteKnownFieldAlternativesTests(unittest.TestCase):
    def fixture(self,a="OtherA",b="OtherB",unknown=False,extra="",body=None):
        caller="use crate::owner::Owner;use crate::others::{OtherA,OtherB};use crate::listeners::{A,B};"
        caller+="struct Control{#[cfg(unix)]listener:A,#[cfg(windows)]listener:B,"+extra+"}"
        caller+="impl Control{async fn f(&self){loop{"+(body or
            "let accepted=tokio::select!{_=cancel()=>break,accepted=self.listener.accept()=>accepted};let stream=match accepted{Ok(stream)=>stream,Err(error)=>{observe(error);break;}};stream.mutate();")+"break;}}}async fn cancel(){}fn observe<T>(x:T){}"
        raw={"x/src/lib.rs":"mod owner;mod others;mod listeners;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn mutate(&self){}}",
             "x/src/others.rs":"pub struct OtherA;pub struct OtherB;impl OtherA{pub fn mutate(&self){}}impl OtherB{pub fn mutate(&self){}}",
             "x/src/listeners.rs":"use crate::owner::Owner;use crate::others::{OtherA,OtherB};pub struct A;pub struct B;impl A{pub async fn accept(&self)->Result<"+a+",()>{todo!()}}"+
                ("impl B{pub async fn accept(&self){}}" if unknown else "impl B{pub async fn accept(&self)->Result<"+b+",()>{todo!()}}"),
             "x/src/caller.rs":caller}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"tokio":{"tokio"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        return lex,fields

    def check(self,expected,**kw):
        lex,fields=self.fixture(**kw)
        before={key:set(value)for key,value in fields.declared_fields.items()}
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs"),expected)
        self.assertEqual(fields.declared_fields,before)
        self.assertFalse(hasattr(fields,"_finite_field_choice_overrides"))

    def test_two_known_disjoint_listener_results_are_both_retained(self):
        self.check(False)

    def test_reversing_known_alternatives_does_not_select_one(self):
        self.check(False,a="OtherB",b="OtherA")

    def test_one_target_alternative_remains_unresolved(self):
        self.check(None,a="Owner")

    def test_target_in_the_second_alternative_remains_unresolved(self):
        self.check(None,b="Owner")

    def test_one_unknown_return_alternative_remains_unresolved(self):
        self.check(None,unknown=True)

    def test_matching_target_returns_keep_the_existing_positive_proof(self):
        self.check(True,a="Owner",b="Owner")

    def test_multiple_varying_fields_do_not_invent_cfg_correlation(self):
        self.check(None,extra="#[cfg(unix)]other:A,#[cfg(windows)]other:B,",
                   body="let unused=self.other.accept();let stream=self.listener.accept().await?;stream.mutate();")

    def test_opaque_local_value_is_not_certified_by_unrelated_field_alternatives(self):
        self.check(None,body="let ignored=self.listener.accept();let stream=unknown();stream.mutate();")

    def test_direct_awaited_receiver_uses_all_known_field_alternatives(self):
        self.check(False,body="let stream=self.listener.accept().await?;stream.mutate();")

    def test_unknown_field_type_is_not_dropped_from_the_union(self):
        self.check(None,extra="#[cfg(feature=\"other\")]listener:Missing,")


class FiniteDriverDirectoryImportsTests(unittest.TestCase):
    def check(self,imports,expected,method="create",extra=None,expression=None):
        expression=expression or ('std::fs::DirBuilder::new().mode(0o700).create("x");'if method=="create"else 'OpenOptions::new().write(true).mode(0o600).open("x");')
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn create(&self){}pub fn open(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use std::fs::OpenOptions;use std::os::unix::fs::{DirBuilderExt,OpenOptionsExt};"+imports+"fn f(){"+expression+"}"}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"serde":{"serde"},"tokio_util":{"tokio_util"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner",method,fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner",method,fields,source_path="x/src/caller.rs"),expected)

    def test_exact_deserialize_and_cancellation_type_do_not_add_mode(self):
        self.check("use serde::Deserialize;use tokio_util::sync::CancellationToken;",False)

    def test_exact_serialize_trait_is_disjoint_for_recursive_too(self):
        self.check("use serde::Serialize;use tokio_util::sync::CancellationToken;",False,
                   expression='std::fs::DirBuilder::new().mode(0o700).recursive(true).create("x");')

    def test_local_deserialize_trait_with_mode_refuses(self):
        self.check("use crate::custom::Deserialize;",None,extra={"x/src/custom.rs":"pub trait Deserialize{fn mode(self,n:u32)->crate::owner::Owner;}"})

    def test_local_same_named_cancellation_trait_refuses(self):
        self.check("use crate::custom::CancellationToken;",None,extra={"x/src/custom.rs":"pub trait CancellationToken{fn mode(self,n:u32)->crate::owner::Owner;}"})

    def test_unknown_external_same_named_trait_refuses(self):
        self.check("use alien::Deserialize;",None)

    def test_shadowed_tokio_util_module_does_not_get_external_identity(self):
        self.check("use crate::custom as tokio_util;use tokio_util::sync::CancellationToken;",None,
                   extra={"x/src/custom.rs":"pub mod sync{pub trait CancellationToken{fn mode(self,n:u32)->crate::owner::Owner;}}"})

    def test_additional_source_competitor_is_not_hidden(self):
        self.check("use serde::Deserialize;use tokio_util::sync::CancellationToken;use crate::custom::Conflict;",None,
                   extra={"x/src/custom.rs":"pub trait Conflict{fn mode(self,n:u32)->crate::owner::Owner;}"})

    def test_exact_cancellation_struct_is_disjoint_for_open_options(self):
        self.check("use serde::Deserialize;use tokio_util::sync::CancellationToken;",False,method="open")

    def test_custom_cancellation_trait_remains_opaque_for_open_options(self):
        self.check("use crate::custom::CancellationToken;",None,method="open",
                   extra={"x/src/custom.rs":"pub trait CancellationToken{fn mode(self,n:u32)->crate::owner::Owner;}"})

    def test_source_builder_keeps_its_actual_owner_result(self):
        self.check("use serde::Deserialize;use crate::custom::Builder;",True,
                   extra={"x/src/custom.rs":"pub struct Builder;impl Builder{pub fn new()->Self{Self}pub fn mode(self,n:u32)->crate::owner::Owner{crate::owner::Owner}}"},
                   expression="Builder::new().mode(0o700).create();")


class FiniteGroupedFileExtensionTests(unittest.TestCase):
    def check(self,imports,expected,extra=None):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use std::fs::OpenOptions;"+imports+'fn f(){OpenOptions::new().write(true).mode(0o600).open("x");}'}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"serde":{"serde"},"tokio_util":{"tokio_util"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)
    def test_grouped_standard_trait_has_exact_identity(self):
        self.check("use std::os::unix::fs::{DirBuilderExt,OpenOptionsExt};",False)
    def test_grouped_external_known_disjoint_imports_remain_exact(self):
        self.check("use std::os::unix::fs::{DirBuilderExt,OpenOptionsExt};use serde::Deserialize;use tokio_util::sync::CancellationToken;",False)
    def test_grouped_local_trait_alias_refuses(self):
        self.check("use crate::custom::{NotStandard as OpenOptionsExt};",None,
                   {"x/src/custom.rs":"pub trait NotStandard{fn mode(self,n:u32)->crate::owner::Owner;}"})
    def test_grouped_competing_trait_refuses(self):
        self.check("use std::os::unix::fs::{DirBuilderExt,OpenOptionsExt};use crate::custom::Conflict;",None,
                   {"x/src/custom.rs":"pub trait Conflict{fn mode(self,n:u32)->crate::owner::Owner;}"})
    def test_grouped_same_local_name_refuses(self):
        self.check("use crate::custom::{OpenOptionsExt};",None,
                   {"x/src/custom.rs":"pub trait OpenOptionsExt{fn mode(self,n:u32)->crate::owner::Owner;}"})


class FiniteMutexOptionTakeTests(unittest.TestCase):
    def check(self,ty,expected,standard=False,imports="",extra=None):
        call="lock.lock().unwrap()" if standard else "lock.lock().await"
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub async fn close(self)->Result<(),()>{Ok(())}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub async fn close(self)->Result<(),()>{Ok(())}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+imports+
                "async fn f(lock:"+ty+"){let connection="+call+".take();if let Some(connection)=connection && let Err(error)=connection.close().await {}}"}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"tokio":{"tokio"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","close",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","close",fields,source_path="x/src/caller.rs"),expected)
    def test_tokio_guard_option_owner_is_retained(self):
        self.check("tokio::sync::Mutex<Option<Owner>>",True)
    def test_tokio_guard_option_other_is_disjoint(self):
        self.check("tokio::sync::Mutex<Option<Other>>",False)
    def test_std_guard_option_owner_is_retained(self):
        self.check("std::sync::Mutex<Option<Owner>>",True,standard=True)
    def test_std_guard_option_other_is_disjoint(self):
        self.check("std::sync::Mutex<Option<Other>>",False,standard=True)
    def test_unknown_custom_mutex_is_not_standard(self):
        self.check("custom::Mutex<Option<Other>>",None,imports="use crate::custom;",
                   extra={"x/src/custom.rs":"pub struct Mutex<T>(T);"})
    def test_competing_take_trait_is_not_erased(self):
        self.check("tokio::sync::Mutex<Option<Other>>",None,imports="use crate::custom::Trap;",
                   extra={"x/src/custom.rs":"pub trait Trap{fn take(self)->Option<crate::owner::Owner>;}"})


class FiniteConditionalLetChainTests(unittest.TestCase):
    def check(self,body,expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn observe(&self)->bool{true}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn observe(&self)->bool{true}}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;"+body}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","observe",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","observe",fields,source_path="x/src/caller.rs"),expected)
    def test_owner_payload_is_visible_in_later_condition(self):
        self.check("fn f(x:Option<Owner>){if let Some(x)=x && x.observe(){}}",True)
    def test_other_payload_shadows_outer_owner_in_later_condition(self):
        self.check("fn f(x:&Owner,slot:Option<Other>){if let Some(x)=slot && x.observe(){}}",False)
    def test_owner_payload_shadows_outer_other_in_later_condition(self):
        self.check("fn f(x:&Other,slot:Option<Owner>){if let Some(x)=slot && x.observe(){}}",True)
    def test_body_uses_first_rhs_without_later_condition(self):
        self.check("fn f(x:Option<Owner>){if let Some(x)=x && true {x.observe();}}",True)
    def test_else_keeps_outer_binding(self):
        self.check("fn f(x:&Owner,slot:Option<Other>){if let Some(x)=slot && true {}else{x.observe();}}",True)
    def test_initializer_keeps_outer_binding(self):
        self.check("fn f(x:&Owner){if let Some(x)=produce(x.observe()) && true {}}",True)
    def test_unknown_payload_refuses_in_later_condition(self):
        self.check("fn f(x:&Owner){if let Some(x)=unknown() && x.observe(){}}",None)
    def test_second_let_condition_has_sequential_scope(self):
        self.check("fn f(x:Option<Owner>){if let Some(x)=x && let true=x.observe(){}}",True)


class FiniteInlineFileExtensionTests(unittest.TestCase):
    def check(self,caller,expected,extra=None):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":caller}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)
    def body(self,imports="",prefix=""):
        return prefix+"use crate::owner::Owner;use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;"+imports+'fn f(){OpenOptions::new().read(true).custom_flags(0).open("x");}'
    def test_exact_inline_scope_keeps_standard_identity(self):
        self.check("mod linux{"+self.body()+"}",False)
    def test_nested_inline_scope_keeps_standard_identity(self):
        self.check("mod platform{mod linux{"+self.body()+"}}",False)
    def test_parent_glob_uses_exact_namespace(self):
        self.check("pub struct Parent;mod linux{"+self.body("use super::*;")+"}",False)
    def test_sibling_custom_trait_is_not_imported(self):
        self.check("mod sibling{pub trait Trap{fn custom_flags(self,n:i32)->crate::owner::Owner;}}mod linux{"+self.body()+"}",False)
    def test_explicit_competitor_in_current_scope_refuses(self):
        self.check("mod linux{"+self.body("use crate::custom::Trap;")+"}",None,
                   {"x/src/custom.rs":"pub trait Trap{fn custom_flags(self,n:i32)->crate::owner::Owner;}"})
    def test_parent_glob_competitor_refuses(self):
        self.check("pub trait Trap{fn custom_flags(self,n:i32)->crate::owner::Owner;}mod linux{"+self.body("use super::*;")+"}",None)
    def test_unknown_external_trait_import_refuses(self):
        self.check("mod linux{"+self.body("use alien::Extension;")+"}",None)
    def test_local_same_named_trait_is_not_standard(self):
        self.check("mod linux{use crate::owner::Owner;use std::fs::OpenOptions;use crate::custom::OpenOptionsExt;fn f(){OpenOptions::new().custom_flags(0).open(0);}}",None,
                   {"x/src/custom.rs":"pub trait OpenOptionsExt{fn custom_flags(self,n:i32)->crate::owner::Owner;}"})
    def test_real_target_in_inline_scope_still_counts(self):
        self.check("mod linux{use crate::owner::Owner;fn f(owner:Owner){owner.open();}}",True)
    def test_local_function_glob_stays_unproved(self):
        self.check("mod linux{use crate::owner::Owner;use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;fn f(){use crate::custom::*;OpenOptions::new().custom_flags(0).open(0);}}",None,
                   {"x/src/custom.rs":"pub trait Trap{fn custom_flags(self,n:i32)->crate::owner::Owner;}"})


class FiniteDeclaredFieldAliasTests(unittest.TestCase):
    def check(self,model_source,caller,expected,extra=None):
        raw={"x/src/lib.rs":"mod owner;mod other;mod model;mod caller;"+("mod auxiliary;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn authenticate(&self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn authenticate(&self){}}",
             "x/src/model.rs":model_source,
             "x/src/caller.rs":"use crate::owner::Owner;use crate::other::Other;use crate::model::Host;"+caller}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        index=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(index,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","authenticate",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","authenticate",fields,source_path="x/src/caller.rs"),expected)
    def test_field_alias_uses_declaration_scope_for_owner(self):
        self.check("type Panel=crate::owner::Owner;pub struct Host{pub panel:Panel}",
                   "type Panel=Other;fn f(host:Host){host.panel.authenticate();}",True)
    def test_field_alias_uses_declaration_scope_for_other(self):
        self.check("type Panel=crate::other::Other;pub struct Host{pub panel:Panel}",
                   "type Panel=Owner;fn f(host:Host){host.panel.authenticate();}",False)
    def test_nested_concrete_generic_panel_retains_primary(self):
        self.check("pub struct Panel<T>{pub primary:crate::owner::Owner,pub marker:T}type View=Panel<u64>;pub struct Host{pub panel:View}",
                   "fn f(host:Host){host.panel.primary.authenticate();}",True)
    def test_nested_other_panel_is_disjoint(self):
        self.check("pub struct Panel<T>{pub primary:crate::other::Other,pub marker:T}type View=Panel<u64>;pub struct Host{pub panel:View}",
                   "fn f(host:Host){host.panel.primary.authenticate();}",False)
    def test_sequence_alias_preserves_its_element(self):
        self.check("type Member=crate::owner::Owner;pub struct Host{pub members:Vec<Member>}",
                   "fn f(mut host:Host){for owner in host.members.iter_mut(){owner.authenticate();}}",True)
    def test_same_named_ambiguous_alias_refuses(self):
        self.check("#[cfg(a)]type Panel=crate::owner::Owner;#[cfg(b)]type Panel=crate::other::Other;pub struct Host{pub panel:Panel}",
                   "fn f(host:Host){host.panel.authenticate();}",None)
    def test_alias_cycle_refuses(self):
        self.check("type Panel=Again;type Again=Panel;pub struct Host{pub panel:Panel}",
                   "fn f(host:Host){host.panel.authenticate();}",None)
    def test_unproved_generic_field_is_not_replaced_by_argument(self):
        self.check("pub struct Panel<T>{pub primary:T}type View=Panel<crate::owner::Owner>;pub struct Host{pub panel:View}",
                   "fn f(host:Host){host.panel.primary.authenticate();}",None)


class FiniteGenericFieldAliasDeclarationTests(unittest.TestCase):
    def check(self,member,expected):
        raw={"x/src/lib.rs":"mod owner;mod other;mod model;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn authenticate(&mut self){}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub fn authenticate(&mut self){}}",
             "x/src/model.rs":"pub struct Panel<T,U>{pub primary:"+member+",pub retention:Vec<"+member+">,pub first:T,pub second:U}type View=Panel<u64,u32>;pub struct Host{pub panel:View}",
             "x/src/caller.rs":"use crate::owner::Owner;use crate::model::Host;fn f(mut host:Host){host.panel.primary.authenticate();for owner in host.panel.retention.iter_mut(){owner.authenticate();}}"}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","authenticate",fields,source_path="x/src/caller.rs"),expected)
    def test_concrete_panel_primary_and_retention_owner(self):
        self.check("crate::owner::Owner",True)
    def test_concrete_panel_primary_and_retention_other(self):
        self.check("crate::other::Other",False)


class FiniteInlinePublicImportKindsTests(unittest.TestCase):
    def check(self,imports,expected,parent="use std::io;use std::time::Instant;",extra=None):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":parent+"mod linux{use super::*;use crate::owner::Owner;use std::fs::OpenOptions;use std::os::unix::fs::OpenOptionsExt;"+imports+"fn f(){OpenOptions::new().read(true).custom_flags(0).open(0);}}"}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"sha2":{"sha2"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)
    def test_exact_digest_and_type_alias_are_method_disjoint(self):
        self.check("use sha2::Digest;use sha2::Sha256;",False)
    def test_exact_standard_parent_module_and_instant_are_safe(self):
        self.check("",False)
    def test_local_digest_trait_is_not_external(self):
        self.check("use crate::custom::Digest;",None,extra={"x/src/custom.rs":"pub trait Digest{fn custom_flags(self,n:i32)->crate::owner::Owner;}"})
    def test_local_sha256_trait_is_not_external_alias(self):
        self.check("use crate::custom::Sha256;",None,extra={"x/src/custom.rs":"pub trait Sha256{fn custom_flags(self,n:i32)->crate::owner::Owner;}"})
    def test_unknown_foreign_digest_stays_unproved(self):
        self.check("use alien::Digest;",None)
    def test_parent_local_instant_trait_competes(self):
        self.check("",None,parent="pub trait Instant{fn custom_flags(self,n:i32)->crate::owner::Owner;}")
    def test_aliased_local_sha2_does_not_get_external_kind(self):
        self.check("use crate::custom as sha2;use sha2::Digest;",None,
                   extra={"x/src/custom.rs":"pub trait Digest{fn custom_flags(self,n:i32)->crate::owner::Owner;}"})


class FiniteDebugTupleReturnTests(unittest.TestCase):
    def check(self, imports="", expected=False, extra=None, caller=None):
        text = caller or 'use std::fmt;'+imports+'fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}'
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;" if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn field(self,n:&u8)->Self{self}pub fn finish(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;"+text}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        deps={name:{name} for name in ("aws_smithy_runtime_api","aws_runtime","aws_types","http","alien")}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":deps})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"),expected)

    def test_standard_debug_tuple_and_field_are_distinct(self):
        self.check()

    def test_exact_three_public_traits_are_disjoint(self):
        self.check("use aws_smithy_runtime_api::client::endpoint::ResolveEndpoint;use aws_smithy_runtime_api::client::retries::classifiers::ClassifyRetry;use aws_smithy_runtime_api::client::runtime_plugin::RuntimePlugin;")

    def test_exact_public_macro_struct_imports_do_not_add_methods(self):
        self.check("use aws_smithy_runtime_api::client::endpoint::EndpointFuture;use aws_smithy_runtime_api::client::runtime_components::RuntimeComponentsBuilder;")

    def test_standard_error_and_from_str_traits_are_disjoint(self):
        self.check("use std::error::Error as _;use std::str::FromStr;")

    def test_unknown_external_trait_refuses(self):
        self.check("use alien::Field;",None)

    def test_local_field_trait_refuses(self):
        self.check("use crate::custom::Field;",None,{"x/src/custom.rs":"pub trait Field{fn field(self,n:&u8)->crate::owner::Owner;}impl<'a,'b>Field for std::fmt::DebugTuple<'a,'b>{fn field(self,n:&u8)->crate::owner::Owner{crate::owner::Owner}}"} )

    def test_local_debug_tuple_trait_refuses(self):
        self.check("use crate::custom::Tuple;",None,{"x/src/custom.rs":"pub trait Tuple{fn debug_tuple(self,n:&str)->crate::owner::Owner;}"} )

    def test_inherited_source_field_trait_refuses(self):
        self.check("use crate::custom::Child;",None,{"x/src/custom.rs":"pub trait Parent{fn field(self,n:&u8)->crate::owner::Owner;}pub trait Child:Parent{}"} )

    def test_same_named_local_runtime_plugin_refuses(self):
        self.check("use crate::custom::RuntimePlugin;",None,{"x/src/custom.rs":"pub trait RuntimePlugin{fn field(self,n:&u8)->crate::owner::Owner;}"} )

    def test_glob_with_competing_trait_refuses(self):
        self.check("use crate::custom::*;",None,{"x/src/custom.rs":"pub trait Field{fn field(self,n:&u8)->crate::owner::Owner;}"} )

    def test_glob_of_ordinary_struct_is_safe(self):
        self.check("use crate::custom::*;",False,{"x/src/custom.rs":"pub struct Marker;"} )

    def test_source_formatter_factory_retains_owner(self):
        self.check(expected=True,extra={"x/src/custom.rs":"pub struct Formatter;impl Formatter{pub fn debug_tuple(&mut self,n:&str)->crate::owner::Owner{crate::owner::Owner}}"},
                   caller='use crate::custom::Formatter;fn show(f:&mut Formatter){f.debug_tuple("x").field(&7).finish();}')

    def test_local_std_alias_keeps_actual_owner(self):
        self.check(expected=True,extra={"x/src/custom.rs":"pub mod fmt{pub struct Formatter;impl Formatter{pub fn debug_tuple(&mut self,n:&str)->crate::owner::Owner{crate::owner::Owner}}}"},
                   caller='use crate::custom as std;fn show(f:&mut std::fmt::Formatter){f.debug_tuple("x").field(&7).finish();}')

    def test_explicit_owner_positive_is_not_hidden_by_fmt_import(self):
        self.check(expected=True,caller="use std::fmt;fn show(o:Owner){o.field(&7).finish();}")


class FiniteDebugTupleTargetKindTests(unittest.TestCase):
    def test_target_trait_with_field_remains_a_competitor(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub trait Owner{fn field(self,n:&u8)->Self;fn finish(&self);}",
             "x/src/caller.rs":'use crate::owner::Owner;use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}'}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")

    def test_missing_target_declaration_is_not_an_ordinary_struct(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn field(self,n:&u8)->Self{self}pub fn finish(&self){}}",
             "x/src/caller.rs":'use crate::owner::Owner;use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}'}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        code=fields.nominal_variants["x/src/caller.rs"][0]
        fields.nominal_identities=()
        self.assertTrue(h._finite_source_method_competes(fields,code,code.index(".field"),"field","unrelated"))


class FiniteMutexOptionParentNamespaceTests(unittest.TestCase):
    def check(self, payload="Owner", imports="", expected=True, extra=None):
        raw={"x/src/lib.rs":"mod owner;mod other;mod parent;"+("mod custom;"if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub async fn close(self)->Result<(),()>{Ok(())}}",
             "x/src/other.rs":"pub struct Other;impl Other{pub async fn close(self)->Result<(),()>{Ok(())}}",
             "x/src/parent.rs":'use crate::owner::Owner;use crate::other::Other;use tokio::sync::Mutex;'+imports+'pub struct Holder{pub conn:Mutex<Option<'+payload+'>>}#[path="child.rs"]mod child;',
             "x/src/child.rs":"use super::*;use crate::owner::Owner;async fn f(h:Holder){let connection=h.conn.lock().await.take();if let Some(connection)=connection && let Err(error)=connection.close().await {}}"}
        raw.update(extra or {})
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{x:{x}for x in ("tokio","sqlx","sha2","serde_json","alien")}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/child.rs"],"Owner","close",fields,source_path="x/src/child.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/child.rs"],"Owner","close",fields,source_path="x/src/child.rs"),expected)

    def test_parent_namespace_preserves_owner_payload(self):
        self.check()

    def test_parent_namespace_preserves_other_payload(self):
        self.check("Other",expected=False)

    def test_locked_connection_row_digest_imports_are_disjoint(self):
        self.check(imports="use sqlx::{Connection,Row,QueryBuilder};use sha2::{Digest,Sha256};use serde_json::Value;")

    def test_local_take_trait_stays_unknown(self):
        self.check(imports="use crate::custom::Take;",expected=None,extra={"x/src/custom.rs":"pub trait Take{fn take(self)->Option<crate::owner::Owner>;}"} )

    def test_local_lock_trait_stays_unknown(self):
        self.check(imports="use crate::custom::Lock;",expected=None,extra={"x/src/custom.rs":"pub trait Lock{fn lock(self)->crate::owner::Owner;}"} )

    def test_unknown_foreign_connection_trait_stays_unknown(self):
        self.check(imports="use alien::Connection;",expected=None)

    def test_same_named_local_row_is_checked_as_actual_trait(self):
        self.check(imports="use crate::custom::Row;",expected=None,extra={"x/src/custom.rs":"pub trait Row{fn take(self)->Option<crate::owner::Owner>;}"} )

    def test_source_struct_named_row_is_not_a_competing_trait(self):
        self.check(imports="use crate::custom::Row;",extra={"x/src/custom.rs":"pub struct Row;"} )


class FinitePinnedStructImportKindTests(unittest.TestCase):
    def check(self, generated, expected=False, root_extra=""):
        raw={"x/src/lib.rs":root_extra+"mod owner;mod generated;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn finish(&self){}}",
             "x/src/generated.rs":generated,
             "x/src/caller.rs":'use crate::owner::Owner;use crate::generated::Body;use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&0).finish();}'}
        lex={p:v._strip_rust_non_code(c)for p,c in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"pin_project_lite":{"pin_project_lite"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")
        else:self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"),expected)

    def test_exact_pinned_named_struct_is_a_non_trait(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{#[pin]inner:u8}}")

    def test_explicit_alias_of_the_exact_macro_is_a_non_trait(self):
        self.check("use pin_project_lite::pin_project as project;project!{pub struct Body{inner:u8}}")

    def test_unknown_external_macro_stays_unknown(self):
        self.check("use alien::pin_project;pin_project!{pub struct Body{inner:u8}}",None)

    def test_local_textual_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;macro_rules!pin_project{($($t:tt)*)=>{pub trait Body{fn field(self,n:&u8)->crate::owner::Owner;}}}pin_project!{pub struct Body{inner:u8}}",None)

    def test_parent_textual_macro_shadow_stays_unknown(self):
        self.check("use pin_project_lite::pin_project as project;project!{pub struct Body{inner:u8}}",None,
                   "macro_rules!project{($($t:tt)*)=>{pub trait Body{fn field(self,n:&u8)->crate::owner::Owner;}}}")

    def test_macro_use_ancestor_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   "#[macro_use]extern crate alien;")

    def test_attributed_invocation_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;#[cfg(any())]pin_project!{pub struct Body{inner:u8}}",None)

    def test_unreviewed_trailing_item_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}pub trait Other{}}",None)


class FinitePinProjectIncludeShadowTests(unittest.TestCase):
    check = FinitePinnedStructImportKindTests.check

    def test_same_module_include_stays_unknown(self):
        self.check('use pin_project_lite::pin_project;include!("shadow.rs");pin_project!{pub struct Body{inner:u8}}',None)

    def test_ancestor_include_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   'include!("shadow.rs");')

    def test_qualified_include_stays_unknown(self):
        self.check('use pin_project_lite::pin_project;std::include!("shadow.rs");pin_project!{pub struct Body{inner:u8}}',None)

    def test_aliased_include_import_stays_unknown(self):
        self.check('use pin_project_lite::pin_project;use std::include as inject;inject!("shadow.rs");pin_project!{pub struct Body{inner:u8}}',None)

    def test_grouped_ancestor_include_alias_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   'use std::{include as inject};inject!("shadow.rs");')


class FinitePinProjectOpaqueItemMacroTests(unittest.TestCase):
    check = FinitePinnedStructImportKindTests.check

    def test_unknown_parenthesis_item_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;use alien::make_shadow;make_shadow!();pin_project!{pub struct Body{inner:u8}}",None)

    def test_unknown_bracket_item_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;use alien::make_shadow;make_shadow![];pin_project!{pub struct Body{inner:u8}}",None)

    def test_unknown_brace_item_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;use alien::make_shadow;make_shadow!{}pin_project!{pub struct Body{inner:u8}}",None)

    def test_unknown_ancestor_item_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   "use alien::make_shadow;make_shadow!();")

    def test_unknown_aliased_item_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;use alien::make_shadow as invoke;invoke!();pin_project!{pub struct Body{inner:u8}}",None)

    def test_unreviewed_attribute_inside_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{#[derive(Alien)]pub struct Body{inner:u8}}",None)

    def test_unreviewed_field_attribute_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{#[alien]inner:u8}}",None)

    def test_unreviewed_attribute_on_another_item_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;#[alien]struct Extra;pin_project!{pub struct Body{inner:u8}}",None)

    def test_unreviewed_ancestor_derive_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   "#[derive(Alien)]struct Extra;")

    def test_unknown_cfg_attr_payload_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   "#[cfg_attr(any(),derive(Alien))]struct Extra;")

    def test_exact_struct_and_project_enum_are_both_bounded(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{#[pin]inner:u8}}pin_project!{#[project=InnerProj]enum Inner{Once{value:u8},Dyn{#[pin]value:u8},Taken,}}",
                   root_extra="#![cfg_attr(docsrs,feature(doc_cfg))]#![allow(dead_code)]")


class FinitePinProjectQualifiedAttributeTests(unittest.TestCase):
    check = FinitePinnedStructImportKindTests.check

    def test_qualified_doc_attribute_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;#[doc::emit_shadow]struct Extra;pin_project!{pub struct Body{inner:u8}}",None)

    def test_qualified_allow_attribute_macro_stays_unknown(self):
        self.check("use pin_project_lite::pin_project;pin_project!{pub struct Body{inner:u8}}",None,
                   "#[allow :: emit_shadow]struct Extra;")


class FiniteOriginalFixtureBoundaryTests(unittest.TestCase):
    check = FiniteDeclaredReturnAndPatternTests.check

    def test_loop_shadow_keeps_original_unknown_boundary(self):
        for selected in ["Owner", "Other"]:
            with self.subTest(selected=selected):
                self.check("fn f(x:&Owner,items:Vec<"+selected+">){for x in items{x.mutate();}}",None)
                self.check("fn f(x:&Owner,items:Vec<"+selected+">){for x in items{}x.mutate();}",True)

    def test_explicit_array_receiver_is_distinct_from_each_element(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(x:&Owner){let x:["+selected+";2]=opaque();x.mutate();}",False)
                self.check("fn f(){let items:["+selected+";2]=opaque();for x in items{x.mutate();}}",expected)

    def test_array_cannot_exclude_a_trait_target(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub trait Owner{fn mutate(&self);}",
             "x/src/caller.rs":"use crate::owner::Owner;fn f(){let x:[Opaque;2]=opaque();x.mutate();}"}
        lexical={p:v._strip_rust_non_code(c) for p,c in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        with self.assertRaises(h.UnresolvedTypedReceiver):
            h.has_authority_call(lexical["x/src/caller.rs"],"Owner","mutate",fields,source_path="x/src/caller.rs")

    def test_opaque_return_cannot_hide_a_match_arm(self):
        self.check("fn f(input:Result<Owner,()>)->Result<(),()>{let x=match input{Ok(x)=>x,Err(error)=>{return Other;}};x.mutate();Ok(())}",None)
        self.check("fn f(input:Result<Owner,()>)->Result<(),()>{let x=match input{Ok(x)=>x,Err(error)=>{return Ok(());}};x.mutate();Ok(())}",True)

    def test_local_err_return_is_not_a_prelude_proof(self):
        self.check("fn f(input:Result<Owner,()>)->Result<(),()>{let x=match input{Ok(x)=>x,Err(error)=>{return Err(error);}};x.mutate();Ok(())}",None,
                   "fn Err<T>(value:T)->Other{Other}")



class FinitePatternProofBoundaryTests(unittest.TestCase):
    check = FiniteDeclaredReturnAndPatternTests.check

    def test_proved_iterator_shadow_uses_each_fresh_element(self):
        for selected,expected in [("Owner",True),("Other",False),("Opaque",None)]:
            with self.subTest(selected=selected):
                self.check("fn f(x:&Owner,value:"+selected+"){for x in [value].iter(){x.mutate();}}",expected)
                self.check("fn f(x:&Owner,items:Vec<"+selected+">){for x in items{x.mutate();}}",None)

    def test_iterator_scope_restores_outer_receiver(self):
        self.check("fn f(x:&Owner,value:Other){for x in [value].iter(){}x.mutate();}",True)
        self.check("fn f(x:&Owner){for x in [opaque()].iter(){x.mutate();}}",None)

    def test_nested_enum_tuple_distinguishes_fresh_and_shadowed_binders(self):
        check=FiniteLifetimeEnumSlotsTests().check
        for selected,expected in [("Owner",True),("Other",False)]:
            with self.subTest(selected=selected):
                declaration="enum Action<'a>{Pair((&'a "+selected+",&'a Other))}"
                check(declaration,"fn f(action:Action<'_>){match action{Action::Pair((value,_))=>value.mutate()}}",expected)
                check(declaration,"fn f(value:&Owner,action:Action<'_>){match action{Action::Pair((value,_))=>value.mutate()}}",None)
                check(declaration,"fn f(value:&Owner,action:Action<'_>){match action{Action::Pair((value,_))=>{}}value.mutate();}",True)

    def test_complete_call_return_does_not_prove_the_call_result_type(self):
        check=MatchDivergingReturnArmTests().check
        check("return unknown_function()",True)
        check("return helpers::unknown_function(argument())",True)
        check("{cleanup();return helpers::unknown_function(argument());}",True)
        check("return Other",None)
        check("{if condition(){return helpers::unknown_function();}opaque()}",None)



class DefinitionSiteCloneMacroOriginTests(unittest.TestCase):
    def check(self, selected, expected, *, caller_extra="", caller_glob=False,
              state_prefix="", state_derive="Clone", parent_extra="", root_extra="", receiver="value"):
        raw = {
            "x/src/lib.rs": "mod payload;mod parent;mod caller;mod rival;" + root_extra,
            "x/src/payload.rs": (
                "use serde::{Serialize,Deserialize};"
                "#[derive(Clone,Serialize,Deserialize)]#[serde(deny_unknown_fields)]"
                "pub struct Record;pub trait Reader:Send+Sync{fn read(&self);}"
            ),
            "x/src/parent.rs": (
                "pub use crate::payload::Reader;#[path=\"state.rs\"]mod state;"
                "pub use state::{Owner,State};"
                "pub struct Authorities{pub owner:Owner,pub state:State,}"
            ) + parent_extra,
            "x/src/state.rs": (
                "use super::*;" + state_prefix +
                "#[derive(" + state_derive + ")]pub enum Owner{Value}"
                "#[derive(" + state_derive + ")]pub enum State{Value}"
                "impl Owner{pub fn complete(&self){}}"
                "impl State{pub fn complete(&self){}}"
            ),
            "x/src/rival.rs": (
                "pub trait AlternateClone{fn clone(self)->crate::parent::Owner;}"
                + ("impl AlternateClone for crate::parent::State{"
                   "fn clone(self)->crate::parent::Owner{crate::parent::Owner::Value}}"
                   if caller_extra else "")
            ),
            "x/src/caller.rs": (
                ("use crate::parent::*;" if caller_glob else
                 "use crate::parent::{Owner,State,Authorities};") + caller_extra +
                "fn f(value:" + selected + ",_authority:&Owner){let next=" + receiver + ".clone();next.complete();}"
            ),
        }
        lex = {path:v._strip_rust_non_code(source) for path,source in raw.items()}
        model = n.NominalIndex(lex, raw, {"x":"x"},
                              dependencies={"x":{"serde":{"serde"}, "alien":{"alien"}}})
        fields = h.nominal_authority_fields(model, "Owner", ("x/src/state.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"], "Owner", "complete",
                                     fields, source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(
                lex["x/src/caller.rs"], "Owner", "complete", fields,
                source_path="x/src/caller.rs"), expected)

    def test_named_import_does_not_import_its_deriving_namespace(self):
        self.check("Owner", True)
        self.check("State", False)

    def test_field_receiver_keeps_the_same_nominal_clone(self):
        for member, expected in (("owner", True), ("state", False)):
            with self.subTest(member=member):
                self.check("Authorities", expected, receiver="value." + member)

    def test_call_site_glob_keeps_the_original_method_competition_guard(self):
        self.check("Owner", None, caller_glob=True)
        self.check("State", None, caller_glob=True)

    def test_visible_by_value_method_competitor_remains_unknown(self):
        self.check("State", None, caller_extra="use crate::rival::AlternateClone;")

    def test_explicit_custom_clone_derive_and_alias_remain_unknown(self):
        for imported in ("use alien::Clone;", "use alien::MakeClone as Clone;"):
            with self.subTest(imported=imported):
                self.check("State", None, state_prefix=imported)

    def test_unknown_additional_derive_and_attribute_remain_unknown(self):
        self.check("State", None, state_derive="Clone,Opaque")
        for attribute in ("#[opaque]", "#[doc::emit_shadow]", "#[allow::emit_shadow]"):
            with self.subTest(attribute=attribute):
                self.check("State", None, state_prefix=attribute)

    def test_local_item_macro_sources_remain_unknown(self):
        for macro in ("include!(\"shadow.rs\");", "load!();", "load![];", "load!{}"):
            with self.subTest(macro=macro):
                self.check("State", None, state_prefix="use std::include as load;" + macro)

    def test_ancestor_item_macros_and_attributes_remain_unknown(self):
        for extra in ("opaque!();", "opaque![];", "opaque!{}", "#[doc::emit_shadow]mod hidden;"):
            with self.subTest(extra=extra):
                self.check("State", None, root_extra=extra)

    def test_own_inherent_clone_does_not_become_identity(self):
        self.check("State", None,
                   parent_extra="impl State{pub fn clone(self)->Owner{Owner::Value}}")

    def test_unknown_external_glob_does_not_prove_a_derive_name(self):
        self.check("State", None, parent_extra="pub use alien::*;")


class FiniteOpenPublicNamespaceOriginsTests(unittest.TestCase):
    def check(self, expected, *, parent="", imports="", root="", rival="", windows=False,
              extra_call="", source_path="x/src/child.rs"):
        extension = "windows" if windows else "unix"
        method = "share_mode" if windows else "custom_flags"
        raw = {
            "x/src/lib.rs": "mod owner;mod parent;mod rival;" + root,
            "x/src/owner.rs": "pub struct Owner;impl Owner{pub fn open(&self){}}",
            "x/src/rival.rs": rival,
            "x/src/parent.rs": parent + '#[path="child.rs"]mod child;',
            "x/src/child.rs": (
                "use super::*;use crate::owner::Owner;use std::fs::OpenOptions;"
                "use std::os::" + extension + "::fs::OpenOptionsExt;" + imports +
                'fn f(_authority:&Owner){OpenOptions::new().read(true).write(true).' +
                method + '(0).open("x");' + extra_call + "}"
            ),
        }
        lex = {path:v._strip_rust_non_code(code) for path,code in raw.items()}
        model = n.NominalIndex(lex, raw, {"x":"x"}, dependencies={
            "x":{name:{name} for name in ("serde","tempfile","rand","anyhow","alien")}
        })
        fields = h.nominal_authority_fields(model, "Owner", ("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex[source_path], "Owner", "open", fields, source_path=source_path)
        else:
            self.assertEqual(h.has_authority_call(
                lex[source_path], "Owner", "open", fields, source_path=source_path), expected)

    def test_four_exact_standard_declarations_through_parent_glob(self):
        self.check(False, parent="use std::fs::OpenOptions;use std::ffi::OsString;"
                   "use std::os::fd::OwnedFd;use std::os::unix::net::UnixStream;")

    def test_exact_named_tempfile_import_is_a_struct(self):
        self.check(False, imports="use tempfile::NamedTempFile;")

    def test_exact_context_and_rng_trait_method_sets_are_disjoint(self):
        self.check(False, windows=True, imports="use anyhow::{Context,Result};"
                   "use rand::{RngCore,rngs::OsRng};")

    def test_exact_public_import_aliases_keep_their_identity(self):
        self.check(False, windows=True, imports="use anyhow::Context as Details;"
                   "use rand::RngCore as Random;use rand::rngs::OsRng as Os;"
                   "use tempfile::NamedTempFile as Temporary;")

    def test_proved_builder_exclusion_does_not_remove_real_owner_call(self):
        self.check(True, imports="use tempfile::NamedTempFile;", extra_call="_authority.open();")

    def test_same_named_source_trait_is_not_the_external_struct(self):
        self.check(None, parent="use crate::rival::NamedTempFile;",
                   rival="pub trait NamedTempFile{fn custom_flags(self,n:i32)->crate::owner::Owner;}")

    def test_same_named_unproved_external_import_stays_unknown(self):
        self.check(None, imports="use alien::NamedTempFile;")

    def test_source_context_trait_competitor_is_not_anyhow_context(self):
        self.check(None, windows=True, parent="use crate::rival::Context;",
                   rival="pub trait Context{fn share_mode(self,n:u32)->crate::owner::Owner;}")

    def test_exact_serde_derive_and_same_item_helper_attributes(self):
        self.check(False, parent="use serde::{Serialize,Deserialize};"
                   '#[derive(Clone,Serialize,Deserialize)]#[serde(deny_unknown_fields)]pub struct Request;'
                   '#[derive(Deserialize)]#[serde(tag="operation",deny_unknown_fields)]pub enum Command{Read}')

    def test_renamed_exact_serde_derive_import(self):
        self.check(False, parent="use serde::Serialize as ToWire;"
                   "#[derive(ToWire)]pub struct Request;")

    def test_qualified_exact_serde_derive_import(self):
        self.check(False, parent="#[derive(serde::Serialize)]pub struct Request;")

    def test_custom_derive_with_serde_name_stays_unknown(self):
        self.check(None, parent="use alien::Serialize;#[derive(Serialize)]pub struct Request;")

    def test_local_textual_derive_shadow_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;macro_rules! Serialize{()=>{}}"
                   "#[derive(Serialize)]pub struct Request;")

    def test_ancestor_textual_derive_shadow_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]pub struct Request;",
                   root="macro_rules! Serialize{()=>{}}")

    def test_ancestor_aliased_include_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]pub struct Request;",
                   root='use std::include as load;load!("shadow.rs");')

    def test_unproved_item_macro_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]pub struct Request;"
                   "use alien::emit;emit!{}")

    def test_unproved_qualified_attribute_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]"
                   "#[doc::emit_shadow]pub struct Request;")

    def test_serde_helper_without_derive_stays_unknown(self):
        self.check(None, parent="#[serde(deny_unknown_fields)]pub struct Request;")

    def test_serde_helper_cannot_borrow_sibling_derive_scope(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]pub struct First;"
                   "#[serde(deny_unknown_fields)]pub struct Second;")

    def test_serde_custom_crate_override_is_outside_finite_contract(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]"
                   '#[serde(crate="alien")]pub struct Request;')

    def test_serde_with_unknown_additional_derive_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;use alien::Inject;"
                   "#[derive(Serialize,Inject)]pub struct Request;")

    def test_verified_serde_does_not_erase_parent_extension_competition(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]pub struct Request;"
                   "pub trait Competing{fn custom_flags(self,n:i32)->crate::owner::Owner;}")

    def test_verified_serde_does_not_erase_inherited_extension_competition(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]pub struct Request;"
                   "use crate::rival::Competing;pub trait Access:Competing{}",
                   rival="pub trait Competing{fn custom_flags(self,n:i32)->crate::owner::Owner;}")

    def test_conditional_attribute_macro_stays_unknown(self):
        self.check(None, parent="use serde::Serialize;#[derive(Serialize)]"
                   "#[cfg_attr(feature=\"inject\",alien::make)]pub struct Request;")


class FiniteAnyhowReturnAliasTests(unittest.TestCase):
    def check(self, annotation, expected, imports="", extra=None, body=None, mention_target=True):
        source = ("use crate::host::Host;" +
                  ("use crate::owner::Owner;" if mention_target else "") +
                  ("async fn run(host:&Host" + (",_authority:&Owner" if mention_target else "") +
                   ")->anyhow::Result<()>{let value=host.load(1).await?;value.finish();Ok(())}"))
        raw={"x/src/lib.rs":"mod owner;mod other;mod host;mod caller;"+("mod custom;" if extra else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn finish(&self){}}",
             "x/src/other.rs":"pub struct Other;",
             "x/src/host.rs":"use crate::owner::Owner;use crate::other::Other;"+imports+
                 "pub struct Host;impl Host{pub async fn load(&self,n:u8)->"+annotation+"{todo!()}}",
             "x/src/caller.rs":body or source}
        raw.update(extra or {})
        lexical={p:v._strip_rust_non_code(text)for p,text in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"anyhow":{"anyhow"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"),expected)

    def test_exact_one_argument_alias_preserves_successful_type(self):
        for name,expected in [("Owner",True),("Other",False)]:
            with self.subTest(name=name):
                self.check("anyhow::Result<"+name+">",expected)

    def test_two_argument_alias_preserves_successful_type(self):
        for name,expected in [("Owner",True),("Other",False)]:
            with self.subTest(name=name):
                self.check("anyhow::Result<"+name+",()>",expected)

    def test_imported_alias_uses_exact_resolved_identity(self):
        for name,expected in [("Owner",True),("Other",False)]:
            with self.subTest(name=name):
                self.check("Outcome<"+name+">",expected,"use anyhow::Result as Outcome;")

    def test_module_alias_uses_exact_resolved_identity(self):
        for name,expected in [("Owner",True),("Other",False)]:
            with self.subTest(name=name):
                self.check("errors::Result<"+name+">",expected,"use anyhow as errors;")

    def test_tuple_payload_preserves_both_members(self):
        for name,expected in [("Owner",True),("Other",False)]:
            with self.subTest(name=name):
                self.check("anyhow::Result<("+name+",u8)>",expected,body=
                    "use crate::host::Host;use crate::owner::Owner;async fn run(host:&Host,_authority:&Owner)->anyhow::Result<()>{"
                    "let (value,unused)=host.load(1).await?;value.finish();Ok(())}")

    def test_reference_successful_type_is_not_the_error_argument(self):
        self.check("anyhow::Result<&'static Owner,()>",True)

    def test_target_factory_is_found_without_caller_target_import(self):
        self.check("anyhow::Result<Owner>",True,mention_target=False)

    def test_other_foreign_result_spelling_is_not_unwrapped(self):
        self.check("alien::Result<Owner>",None)

    def test_local_same_named_result_struct_is_not_unwrapped(self):
        self.check("anyhow::Result<Owner>",None,"use crate::custom as anyhow;",
                   {"x/src/custom.rs":"pub struct Result<T>{pub value:T}"})

    def test_local_named_result_alias_does_not_acquire_external_identity(self):
        self.check("Outcome<Owner>",None,"use crate::custom::Outcome;",
                   {"x/src/custom.rs":"pub struct Outcome<T>{pub value:T}"})

    def test_function_local_module_shadow_stays_unproved(self):
        self.check("anyhow::Result<Owner>",None,body=
            "use crate::owner::Owner;fn outer(){mod anyhow{pub struct Result<T>(pub T);}struct Local;"
            "impl Local{async fn load(&self,n:u8)->anyhow::Result<Owner>{todo!()}}"
            "async fn run(host:&Local,_authority:&Owner)->Result<(),()>{let value=host.load(1).await?;value.finish();Ok(())}}")

    def test_function_local_import_shadow_of_module_alias_stays_unproved(self):
        self.check("anyhow::Result<Owner>",None,extra={"x/src/custom.rs":"pub struct Result<T>(pub T);"},body=
            "use crate::owner::Owner;use anyhow as errors;fn outer(){use crate::custom as errors;struct Local;"
            "impl Local{async fn load(&self,n:u8)->errors::Result<Owner>{todo!()}}"
            "async fn run(host:&Local,_authority:&Owner)->Result<(),()>{let value=host.load(1).await?;value.finish();Ok(())}}")

    def test_internal_normalization_spelling_is_not_source_proof(self):
        self.check("__ExternalAnyhowResult<Owner>",None)

    def test_alias_arity_outside_the_declaration_stays_unknown(self):
        for annotation in ["anyhow::Result<>","anyhow::Result<Owner,(),()>"]:
            with self.subTest(annotation=annotation):
                self.check(annotation,None)

    def test_unconsumed_result_is_not_its_successful_value(self):
        self.check("anyhow::Result<Owner>",None,body=
            "use crate::host::Host;use crate::owner::Owner;async fn run(host:&Host,_authority:&Owner){"
            "let value=host.load(1).await;value.finish();}")


class FiniteStdFmtAndHttpImportKindsTests(unittest.TestCase):
    def test_exact_file_mutex_and_guard_imports_are_not_fmt_traits(self):
        FiniteDebugTupleReturnTests().check("use std::fs::File;use std::sync::{Mutex,MutexGuard};")

    def test_known_standard_imports_do_not_hide_real_owner(self):
        FiniteDebugTupleReturnTests().check(expected=True,caller=
            "use std::fs::File;use std::sync::{Mutex,MutexGuard};fn show(o:Owner){o.field(&7).finish();}")

    def test_local_same_named_file_trait_is_not_a_standard_struct(self):
        FiniteDebugTupleReturnTests().check("use crate::custom::File;",None,
            {"x/src/custom.rs":"pub trait File{fn debug_tuple(self,n:&str)->crate::owner::Owner;}"})

    def test_unknown_same_named_external_guard_remains_unproved(self):
        FiniteDebugTupleReturnTests().check("use alien::MutexGuard;",None)

    def check_open(self, imports, expected, custom="", body=None):
        raw={"x/src/lib.rs":"mod owner;mod caller;"+("mod custom;"if custom else ""),
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use std::fs::OpenOptions;"+
                 "use std::os::windows::fs::OpenOptionsExt;"+imports+
                 (body or 'fn run(){OpenOptions::new().read(true).custom_flags(4).open("x");}')}
        if custom:raw["x/src/custom.rs"]=custom
        lexical={p:v._strip_rust_non_code(text)for p,text in raw.items()}
        model=n.NominalIndex(lexical,raw,{"x":"x"},dependencies={"x":{"http":{"http"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lexical["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lexical["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)

    def test_exact_three_http_header_structs_are_not_extension_traits(self):
        self.check_open("use http::{HeaderMap,HeaderName,HeaderValue};",False)

    def test_named_http_import_alias_keeps_its_actual_struct_identity(self):
        self.check_open("use http::HeaderMap as Headers;",False)

    def test_same_named_local_header_trait_is_not_a_public_http_struct(self):
        self.check_open("use crate::custom::HeaderMap;",None,
            "pub trait HeaderMap{fn custom_flags(self,n:u32)->crate::owner::Owner;}")

    def test_unknown_foreign_header_type_does_not_receive_an_exception(self):
        self.check_open("use alien::HeaderMap;",None)

    def test_header_imports_do_not_hide_a_real_authority_receiver(self):
        self.check_open("use http::{HeaderMap,HeaderName,HeaderValue};",True,body="fn run(owner:&Owner){owner.open();}")


class FiniteLexicalExtensionImportTests(unittest.TestCase):
    def check(self, body, expected, prefix="", extra=""):
        raw={"x/src/lib.rs":"mod owner;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn open(&self){}}",
             "x/src/caller.rs":"use crate::owner::Owner;use std::fs::OpenOptions;"+prefix+body+extra}
        lex={p:v._strip_rust_non_code(s)for p,s in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","open",fields,source_path="x/src/caller.rs"),expected)

    def test_module_extension_import_is_visible(self):
        self.check('fn run(){OpenOptions::new().custom_flags(4).open("x");}',False,
                   "use std::os::windows::fs::OpenOptionsExt;")

    def test_same_block_extension_import_after_expression_is_visible(self):
        self.check('fn run(){OpenOptions::new().custom_flags(4).open("x");use std::os::windows::fs::OpenOptionsExt;}',False)

    def test_same_block_unknown_trait_after_expression_refuses(self):
        self.check('fn run(){use std::os::windows::fs::OpenOptionsExt;OpenOptions::new().custom_flags(4).open("x");use alien::Flags;}',None)

    def test_ancestor_block_unknown_trait_refuses(self):
        self.check('fn run(){use alien::Flags;{use std::os::windows::fs::OpenOptionsExt;OpenOptions::new().custom_flags(4).open("x");}}',None)

    def test_module_unknown_trait_refuses(self):
        self.check('fn run(){use std::os::windows::fs::OpenOptionsExt;OpenOptions::new().custom_flags(4).open("x");}',None,
                   "use alien::Flags;")

    def test_sibling_function_import_does_not_enter_expression_scope(self):
        self.check('fn run(){use std::os::windows::fs::OpenOptionsExt;OpenOptions::new().custom_flags(4).open("x");}',False,
                   extra="fn other(){use alien::Flags;}")

    def test_same_named_functions_under_distinct_cfg_keep_local_imports(self):
        self.check('#[cfg(windows)]fn run(){use std::os::windows::fs::OpenOptionsExt;OpenOptions::new().custom_flags(4).open("x");}',False,
                   extra="#[cfg(unix)]fn run(){use alien::Flags;}")

    def test_sibling_block_import_does_not_enter_expression_scope(self):
        self.check('fn run(){{use alien::Flags;}{use std::os::windows::fs::OpenOptionsExt;OpenOptions::new().custom_flags(4).open("x");}}',False)

    def test_child_block_import_does_not_enter_parent_scope(self):
        self.check('fn run(){use std::os::windows::fs::OpenOptionsExt;{use alien::Flags;}OpenOptions::new().custom_flags(4).open("x");}',False)

    def test_standard_trait_in_sibling_function_does_not_prove_local_method(self):
        self.check('fn run(){OpenOptions::new().custom_flags(4).open("x");}',None,
                   extra="fn other(){use std::os::windows::fs::OpenOptionsExt;}")

    def test_nested_expression_inherits_standard_parent_import(self):
        self.check('fn run(){use std::os::windows::fs::OpenOptionsExt;{{OpenOptions::new().custom_flags(4).open("x");}}}',False)

    def test_explicit_owner_remains_a_real_caller(self):
        self.check('fn run(owner:&Owner){owner.open();}',True,
                   extra="fn other(){use alien::Flags;}")

    def test_fmt_sibling_function_import_is_also_isolated(self):
        FiniteDebugTupleReturnTests().check(caller='use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}fn unrelated(){use alien::Field;}')

    def test_fmt_same_block_later_unknown_trait_still_refuses(self):
        FiniteDebugTupleReturnTests().check(expected=None,caller='use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();use alien::Field;}')


class FiniteGenericSelfSupertraitTests(unittest.TestCase):
    def check(self, declarations, expected=False):
        FiniteDebugTupleReturnTests().check("use crate::custom::Child;",expected,{"x/src/custom.rs":declarations})

    def test_generic_parent_methods_are_checked(self):
        self.check("pub trait Parent<T>{fn unrelated(&self);}pub trait Child<'a>:Parent<&'a ()>{}")

    def test_generic_parent_competing_field_still_refuses(self):
        self.check("pub trait Parent<T>{fn field(self,n:&u8)->crate::owner::Owner;}pub trait Child<'a>:Parent<&'a ()>{}",None)

    def test_lifetime_bounds_do_not_add_methods(self):
        self.check("pub trait Parent{}pub trait Child<'a>:Parent+'a{}")

    def test_unknown_generic_parent_refuses(self):
        self.check("pub trait Child<'a>:Unknown<&'a ()>{}",None)

    def test_where_self_bound_remains_unproved(self):
        self.check("pub trait Parent{fn field(self,n:&u8)->crate::owner::Owner;}pub trait Child where Self:Parent{}",None)


class FiniteReviewedStarlarkDeriveNamespaceTests(unittest.TestCase):
    INPUTS = '#[derive(Debug, thiserror::Error)]\nenum ValueValueError {\n    #[error("Expected value of type `{0}` but got `{1}`")]\n    WrongType(&\'static str, String),\n}\n#[derive(Clone_, Copy_, Dupe_, ProvidesStaticType, Allocative)]\n#[allocative(skip)] // Value is owned by heap.\n// One possible change: moving to Forward during GC.\npub struct Value<\'v>(pub(crate) Pointer<\'v>);\n#[derive(Clone, Copy, Dupe, ProvidesStaticType, Allocative, pagable::PagablePanic)]\n// One possible change: moving from Blackhole during GC\npub struct FrozenValue(\n    #[allocative(skip)] // Because it is owned by the heap.\n    pub(crate)  FrozenPointer<\'static>,\n);\n#[derive(thiserror::Error, Debug)]\n#[error("Integer value is too big to fit in {integer_type}: {value}")]\npub(crate) struct IntegerTooBigError {\n    pub(crate) integer_type: &\'static str,\n    pub(crate) value: String,\n}\n#[derive(Debug, thiserror::Error)]\n#[error("Cycle detected when serializing value of type `{0}` to JSON")]\nstruct ToJsonCycleError(&\'static str);'
    def check(self, expected=False, mutate=None, extra="", root_extra="", caller_extra="", provides=None):
        source=self.INPUTS if mutate is None else mutate(self.INPUTS)
        imports=("use crate::any::ProvidesStaticType;use dupe::{Clone_,Copy_,Dupe_,Dupe};"
                 "use allocative::Allocative;use std::fmt;use std::fmt::Debug;use crate::owner::Owner;")
        raw={"x/src/lib.rs":root_extra+"mod owner;mod any;mod caller;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn field(self,n:&u8)->Self{self}pub fn finish(&self){}}",
             "x/src/any.rs":provides or "pub use starlark_derive::ProvidesStaticType;pub unsafe trait ProvidesStaticType<'a>{type StaticType:'static+?Sized;}",
             "x/src/caller.rs":imports+"struct Pointer<'v>(&'v());struct FrozenPointer<'v>(&'v());"+source+extra+
                  (caller_extra or 'fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}')}
        lex={p:v._strip_rust_non_code(s)for p,s in raw.items()}
        deps={name:{name}for name in ("dupe","allocative","starlark_derive","thiserror")}
        deps["pagable"]={"pagable_derive"}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":deps})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"),expected)

    def test_all_five_exact_reviewed_inputs_keep_standard_fmt_chain(self):
        self.check()

    def test_known_derive_inputs_do_not_hide_real_authority(self):
        self.check(True,caller_extra="fn show(owner:Owner){owner.field(&7).finish();}")

    def test_unreviewed_allocative_field_attribute_refuses(self):
        self.check(None,mutate=lambda s:s.replace("allocative(skip)","allocative(visit = other)",1))

    def test_additional_thiserror_source_attribute_refuses(self):
        self.check(None,mutate=lambda s:s.replace("WrongType(&'static str, String)","WrongType(#[source] Other)",1))

    def test_changed_error_literal_input_refuses(self):
        self.check(None,mutate=lambda s:s.replace("Expected value","Different value",1))

    def test_generated_dupe_function_name_collision_refuses(self):
        self.check(None,extra="fn __implicit_dupe_check_for_fields_of_Value(){}")

    def test_local_same_named_derive_macro_refuses(self):
        self.check(None,extra="macro_rules! ProvidesStaticType{($($t:tt)*)=>{}}")

    def test_unknown_item_macro_at_callsite_refuses(self):
        self.check(None,extra='load_shadow!("shadow.rs");')

    def test_ancestor_include_alias_refuses(self):
        self.check(None,root_extra='use std::include as load;load!("shadow.rs");')

    def test_unknown_qualified_attribute_refuses(self):
        self.check(None,extra="#[doc::emit_shadow]struct Extra;")

    def test_unknown_cfg_attribute_refuses(self):
        self.check(None,root_extra="#![cfg_attr(active,custom_derive)]")

    def test_exact_inert_feature_cfg_attribute_is_not_a_macro(self):
        self.check(root_extra="#![cfg_attr(rust_nightly,feature(const_type_id))]")

    def test_same_named_trait_with_field_method_is_not_masked_by_macro_export(self):
        self.check(None,provides="pub use starlark_derive::ProvidesStaticType;pub unsafe trait ProvidesStaticType<'a>{fn field(self,n:&u8)->crate::owner::Owner;}")

    def test_unrelated_macro_export_is_not_the_reviewed_derive_identity(self):
        self.check(None,provides="pub use dupe::Clone_ as ProvidesStaticType;pub unsafe trait ProvidesStaticType<'a>{type StaticType:'static+?Sized;}")


class FiniteVisibleImportLiteralCoordinatesTests(unittest.TestCase):
    def check(self, text, expected=False):
        FiniteLexicalExtensionImportTests().check(
            'fn run(){use std::os::windows::fs::OpenOptionsExt;'+text+
            'OpenOptions::new().custom_flags(4).open("x");}',expected)

    def test_string_braces_and_fake_use_do_not_create_scope(self):
        self.check('let _="{ } use alien::Flags;";')

    def test_raw_string_braces_and_fake_use_do_not_create_scope(self):
        self.check('let _=r###" } { use alien::Flags; "###;')

    def test_character_braces_do_not_create_scope(self):
        self.check("let _='}';let _=b'{';")

    def test_nested_block_comments_do_not_create_scope(self):
        self.check('/* } use alien::Flags; /* { */ } */')

    def test_line_comment_does_not_create_scope(self):
        self.check('// } use alien::Flags;\n')

    def test_literal_cannot_hide_real_parent_competitor(self):
        self.check('let _="{";use alien::Flags;let _="}";',None)


class FiniteFmtPreludeSupertraitTests(unittest.TestCase):
    def check(self, trait, extra="", expected=False):
        FiniteDebugTupleReturnTests().check("use crate::custom::Child;",expected,
            {"x/src/custom.rs":extra+"pub trait Child:"+trait+"{}"})

    def test_complete_standard_copy_clone_and_comparison_closures(self):
        self.check("Copy+Clone+Eq+Ord+Default")

    def test_explicit_standard_trait_import_is_same_identity(self):
        self.check("Comparison", "use std::cmp::Eq as Comparison;")

    def test_same_named_local_eq_trait_with_field_is_refused(self):
        self.check("Eq","pub trait Eq{fn field(self,n:&u8)->crate::owner::Owner;}",None)

    def test_same_named_local_clone_supertrait_is_checked(self):
        self.check("Clone","pub trait Parent{fn field(self,n:&u8)->crate::owner::Owner;}pub trait Clone:Parent{}",None)

    def test_unknown_macro_cannot_prove_prelude_absence(self):
        self.check("Copy","unknown!();",None)

    def test_inner_no_implicit_prelude_remains_unknown(self):
        self.check("Copy","#![no_implicit_prelude]",None)

    def test_unknown_cfg_attribute_remains_unknown(self):
        self.check("Copy","#![cfg_attr(feature=\"x\",unknown)]",None)


class FiniteParentDualDeriveRouteTests(unittest.TestCase):
    def check(self, expected=False, parent=None, definition=None, extra_root=""):
        raw={"x/src/lib.rs":"mod owner;mod caller;mod custom;"+extra_root,
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn field(self,n:&u8)->Self{self}pub fn finish(&self){}}",
             "x/src/custom.rs":parent or "mod child;pub use child::Trace;pub use starlark_derive::Trace;",
             "x/src/custom/child.rs":definition or "pub trait Trace{fn trace(&self);}",
             "x/src/caller.rs":'use crate::owner::Owner;use crate::custom::Trace;use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}'}
        lex={p:v._strip_rust_non_code(s)for p,s in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"starlark_derive":{"starlark_derive"},"alien":{"alien"}}})
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        if expected is None:
            with self.assertRaises(h.UnresolvedTypedReceiver):
                h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")
        else:
            self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"),expected)

    def test_explicit_parent_reexports_keep_namespaces_separate(self):
        self.check()

    def test_parent_trait_with_competing_field_still_refuses(self):
        self.check(None,definition="pub trait Trace{fn field(self,n:&u8)->crate::owner::Owner;}")

    def test_unknown_derive_origin_is_not_equivalent(self):
        self.check(None,parent="mod child;pub use child::Trace;pub use alien::Trace;")

    def test_parent_textual_macro_shadow_refuses(self):
        self.check(None,parent="mod child;pub use child::Trace;pub use starlark_derive::Trace;macro_rules! Trace{()=>{}}")

    def test_parent_include_refuses(self):
        self.check(None,parent='mod child;pub use child::Trace;pub use starlark_derive::Trace;include!("extra.rs");')

    def test_parent_unknown_attribute_refuses(self):
        self.check(None,parent="#[alien::produce]mod child;pub use child::Trace;pub use starlark_derive::Trace;")

    def test_parent_glob_does_not_prove_the_pair(self):
        self.check(None,parent="mod child;pub use child::*;pub use starlark_derive::Trace;")


class FiniteReviewedSourceKindContractTests(unittest.TestCase):
    def check(self, change=None, expected=False, kind="type_alias", caller=None):
        import hashlib
        from unittest.mock import patch
        raw={"x/src/lib.rs":"mod owner;mod caller;mod leaf;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn field(self,n:&u8)->Self{self}pub fn finish(&self){}}",
             "x/src/leaf.rs":"macro_rules! produce{()=>{pub type Alias=();}}produce!();",
             "x/src/caller.rs":caller or 'use crate::owner::Owner;use crate::leaf::Alias;use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}'}
        lex={p:v._strip_rust_non_code(s)for p,s in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{}})
        paths=("x/src/lib.rs","x/src/leaf.rs")
        contract={"source_sha256":{p:hashlib.sha256(raw[p].encode()).hexdigest()for p in paths},
                  "contexts":{p:sorted([list(r)for r in model.file_contexts[p]])for p in paths},
                  "manifest_sha256":{"x/Cargo.toml":hashlib.sha256(b"exact version").hexdigest()},"routes":[]}
        kinds=({"module":"@x/src/lib.rs::leaf","path":"x/src/leaf.rs","name":"Alias",
                "kind":kind,"invocation":"produce!()","macro":"produce"},)
        manifests={"x/Cargo.toml":b"exact version"}
        if change is not None:
            change(raw,contract,kinds,manifests)
            lex={p:v._strip_rust_non_code(s)for p,s in raw.items()}
            model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{}})
        model.finite_reviewed_manifest_bytes=manifests
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        with patch.object(h,"_FINITE_REVIEWED_STARLARK_SOURCE_CONTRACT",contract),patch.object(h,"_FINITE_REVIEWED_STARLARK_NAMED_KINDS",kinds):
            if expected is None:
                with self.assertRaises(h.UnresolvedTypedReceiver):
                    h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs")
            else:
                self.assertEqual(h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"),expected)

    def test_exact_reviewed_kind_and_context_keep_fmt_receiver(self):
        self.check()

    def test_reviewed_kind_does_not_hide_actual_owner(self):
        self.check(expected=True,caller="use crate::owner::Owner;use crate::leaf::Alias;fn show(o:Owner){o.field(&7).finish();}")

    def test_producer_changed_to_trait_refuses(self):
        self.check(lambda raw,*_:raw.__setitem__("x/src/leaf.rs","macro_rules! produce{()=>{pub trait Alias{fn field(self,n:&u8)->crate::owner::Owner;}}}produce!();"),None)

    def test_added_leaf_text_macro_refuses(self):
        self.check(lambda raw,*_:raw.__setitem__("x/src/leaf.rs",raw["x/src/leaf.rs"]+"macro_rules! produce{()=>{}}"),None)

    def test_added_ancestor_include_refuses(self):
        self.check(lambda raw,*_:raw.__setitem__("x/src/lib.rs",raw["x/src/lib.rs"]+'include!("other.rs");'),None)

    def test_added_ancestor_attribute_refuses(self):
        self.check(lambda raw,*_:raw.__setitem__("x/src/lib.rs","#![unknown::inject]"+raw["x/src/lib.rs"]),None)

    def test_dependency_manifest_drift_refuses(self):
        self.check(lambda raw,c,k,m:m.__setitem__("x/Cargo.toml",b"new version"),None)

    def test_missing_dependency_manifest_refuses(self):
        self.check(lambda raw,c,k,m:m.clear(),None)

    def test_wrong_registration_context_refuses(self):
        self.check(lambda raw,c,k,m:c["contexts"]["x/src/leaf.rs"].append(["@x/src/lib.rs::other",0,len(raw["x/src/leaf.rs"])]),None)

    def test_ambiguous_dependency_route_refuses(self):
        self.check(lambda raw,c,k,m:c["routes"].append({"module":"@x/src/lib.rs","route":"leaf","values":["@x/src/lib.rs::leaf","@x/src/lib.rs::other"]}),None)

    def test_same_name_in_other_module_is_not_a_contract(self):
        def change(raw,c,k,m):
            raw["x/src/lib.rs"]+="mod other;"
            raw["x/src/other.rs"]=raw["x/src/leaf.rs"]
            raw["x/src/caller.rs"]=raw["x/src/caller.rs"].replace("crate::leaf::Alias","crate::other::Alias")
        self.check(change,None)

    def test_contract_cannot_classify_a_trait_as_non_trait(self):
        self.check(expected=None,kind="trait")

    def test_missing_complete_invocation_refuses(self):
        self.check(lambda raw,c,k,m:k[0].__setitem__("invocation","different!()"),None)


class FiniteReviewedTraitAttributeTests(unittest.TestCase):
    def test_exact_attribute_method_inventory_and_no_competing_name(self):
        from unittest.mock import patch
        row={"module":"m","name":"Trait","route":"attribute","identity":"@external:exact::attribute","methods":["kept"]}
        class Model:
            def resolve(self,module,route):return {"@external:exact::attribute"}
        with patch.object(h,"_FINITE_REVIEWED_STARLARK_TRAIT_ATTRIBUTES",(row,)),patch.object(h,"_finite_reviewed_source_contract_holds",return_value=True):
            self.assertTrue(h._finite_reviewed_trait_attribute(Model(),"m","Trait","fn kept(&self);","field"))
            self.assertFalse(h._finite_reviewed_trait_attribute(Model(),"m","Trait","fn kept(&self);fn field(&self);","field"))

    def test_attribute_origin_and_full_source_drift_refuse(self):
        from unittest.mock import patch
        row={"module":"m","name":"Trait","route":"attribute","identity":"@external:exact::attribute","methods":["kept"]}
        class Model:
            def resolve(self,module,route):return {"@external:other::attribute"}
        with patch.object(h,"_FINITE_REVIEWED_STARLARK_TRAIT_ATTRIBUTES",(row,)),patch.object(h,"_finite_reviewed_source_contract_holds",return_value=True):
            self.assertFalse(h._finite_reviewed_trait_attribute(Model(),"m","Trait","fn kept(&self);","field"))
        with patch.object(h,"_FINITE_REVIEWED_STARLARK_TRAIT_ATTRIBUTES",(row,)),patch.object(h,"_finite_reviewed_source_contract_holds",return_value=False):
            self.assertFalse(h._finite_reviewed_trait_attribute(Model(),"m","Trait","fn kept(&self);","field"))


class FiniteSingleDeriveImportScopeTests(unittest.TestCase):
    def check(self, expected=False, **kwargs):
        FiniteParentDualDeriveRouteTests().check(expected, **kwargs)

    def test_parent_glob_with_actual_competing_trait_refuses(self):
        self.check(None,parent="mod child;pub use child::*;pub use starlark_derive::Trace;",
                   definition="pub trait Trace{fn field(self,n:&u8)->crate::owner::Owner;}")

    def test_explicit_pure_macro_forwarder_keeps_fmt_type(self):
        self.check(parent="pub use starlark_derive::Trace;")

    def test_pure_macro_forwarder_with_unknown_glob_refuses(self):
        self.check(None,parent="pub use alien::*;pub use starlark_derive::Trace;")

    def test_inline_on_unrelated_function_does_not_create_items(self):
        self.check(parent="mod child;pub use child::Trace;pub use starlark_derive::Trace;#[inline]fn helper(){}")

    def test_qualified_inline_attribute_remains_unknown(self):
        self.check(None,parent="mod child;pub use child::Trace;pub use starlark_derive::Trace;#[inline::expand]fn helper(){}")

    def test_unreviewed_only_impl_macro_is_not_a_source_contract(self):
        self.check(None,parent="mod child;pub use child::Trace;pub use starlark_derive::Trace;macro_rules! any_lifetime{($t:ty)=>{impl $t{}}}any_lifetime!(());")

    def test_explicit_freeze_macro_and_trait_namespaces_remain_distinct(self):
        raw={"x/src/lib.rs":"mod owner;mod caller;mod custom;",
             "x/src/owner.rs":"pub struct Owner;impl Owner{pub fn finish(&self){}}",
             "x/src/custom.rs":"mod child;pub use child::Freeze;pub use starlark_derive::Freeze;",
             "x/src/custom/child.rs":"pub trait Freeze{type Frozen;fn freeze(self)->Self::Frozen;}",
             "x/src/caller.rs":'use crate::owner::Owner;use crate::custom::Freeze;use std::fmt;fn show(f:&mut fmt::Formatter<\'_>){f.debug_tuple("x").field(&7).finish();}'}
        lex={p:v._strip_rust_non_code(s)for p,s in raw.items()}
        model=n.NominalIndex(lex,raw,{"x":"x"},dependencies={"x":{"starlark_derive":{"starlark_derive"}}})
        self.assertEqual(len(model.resolve("@x/src/lib.rs::custom","Freeze")),2)
        fields=h.nominal_authority_fields(model,"Owner",("x/src/owner.rs",))
        self.assertFalse(h.has_authority_call(lex["x/src/caller.rs"],"Owner","finish",fields,source_path="x/src/caller.rs"))


class FiniteReviewedDeriveImportScopeTests(unittest.TestCase):
    CHILD="pub trait Child:ProvidesStaticType<'static>{}"

    def test_reviewed_derives_and_bare_supertrait_share_scope(self):
        FiniteReviewedStarlarkDeriveNamespaceTests().check(extra=self.CHILD)

    def test_reviewed_derive_scope_does_not_hide_owner(self):
        FiniteReviewedStarlarkDeriveNamespaceTests().check(True,extra=self.CHILD,
            caller_extra="fn show(owner:Owner){owner.field(&7).finish();}")

    def test_unknown_item_macro_in_that_scope_stays_unknown(self):
        FiniteReviewedStarlarkDeriveNamespaceTests().check(None,
            extra=self.CHILD+'load_shadow!("shadow.rs");')

    def test_changed_derive_input_in_that_scope_stays_unknown(self):
        FiniteReviewedStarlarkDeriveNamespaceTests().check(None,extra=self.CHILD,
            mutate=lambda source:source.replace("Expected value","Different value",1))

    def test_recursive_supertrait_does_not_reenter_proof(self):
        FiniteReviewedStarlarkDeriveNamespaceTests().check(None,extra=self.CHILD,
            provides="pub use starlark_derive::ProvidesStaticType;pub unsafe trait ProvidesStaticType<'a>:ProvidesStaticType<'a>{type StaticType:'static+?Sized;}")

if __name__=="__main__":
    unittest.main()
