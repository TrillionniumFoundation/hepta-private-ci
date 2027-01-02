//! Inspect the actual Rust calls and token boundary, independently of formatting.

use syn::Expr;
use syn::FnArg;
use syn::ImplItem;
use syn::Item;
use syn::Type;
use syn::visit::Visit;
use syn::visit::{self};

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Call {
    Dispatch,
    Revalidate,
    Abort,
    Enter,
    AuthorizedStart,
    PhysicalStart,
}

#[derive(Default)]
struct Calls {
    ordered: Vec<Call>,
    malformed: bool,
}

fn named(expression: &Expr, expected: &str) -> bool {
    matches!(expression, Expr::Path(value) if value.qself.is_none() && value.path.is_ident(expected))
}

fn borrowed(expression: &Expr, expected: &str, mutable: bool) -> bool {
    matches!(expression, Expr::Reference(value)
        if value.mutability.is_some() == mutable && named(&value.expr, expected))
}

impl<'ast> Visit<'ast> for Calls {
    fn visit_expr_method_call(&mut self, expression: &'ast syn::ExprMethodCall) {
        visit::visit_expr_method_call(self, expression);
        let method = expression.method.to_string();
        let arguments: Vec<_> = expression.args.iter().collect();
        let contract = match method.as_str() {
            "prepare" => Some((
                Call::Dispatch,
                named(&expression.receiver, "profile")
                    && arguments.len() == 6
                    && named(arguments[0], "control")
                    && named(arguments[1], "request_id"),
            )),
            "revalidate_cognitive_context" => Some((
                Call::Revalidate,
                named(&expression.receiver, "owner")
                    && arguments.len() == 1
                    && named(arguments[0], "snapshot"),
            )),
            "abort" => Some((
                Call::Abort,
                named(&expression.receiver, "profile")
                    && arguments.len() == 3
                    && named(arguments[0], "control")
                    && named(arguments[1], "pre_effect_abort"),
            )),
            "enter" if named(&expression.receiver, "verified_use") => Some((
                Call::Enter,
                arguments.len() == 1 && borrowed(arguments[0], "authority_binding", false),
            )),
            "request_typed_observed" => Some((
                Call::PhysicalStart,
                named(&expression.receiver, "client")
                    && arguments.len() == 1
                    && matches!(arguments[0], Expr::Struct(value)
                        if value.path.segments.len() == 2
                            && value.path.segments[0].ident == "ClientRequest"
                            && value.path.segments[1].ident == "TurnStart"),
            )),
            _ => None,
        };
        if let Some((call, valid)) = contract {
            self.ordered.push(call);
            self.malformed |= !valid;
        }
    }

    fn visit_expr_call(&mut self, expression: &'ast syn::ExprCall) {
        visit::visit_expr_call(self, expression);
        if named(&expression.func, "send_authorized_turn_start") {
            let arguments: Vec<_> = expression.args.iter().collect();
            self.ordered.push(Call::AuthorizedStart);
            self.malformed |= arguments.len() != 3
                || !borrowed(arguments[0], "client", true)
                || !named(arguments[1], "entered_use")
                || !named(arguments[2], "turn_params");
        }
    }
}

pub(super) fn validate_source(source: &str) -> Result<(), &'static str> {
    validate_sources(
        source,
        include_str!("native_retrieval_execution_lifecycle.rs"),
    )
}

fn validate_sources(source: &str, lifecycle: &str) -> Result<(), &'static str> {
    validate_lifecycle(lifecycle)?;
    let syntax = syn::parse_file(source).map_err(|_| "invalid Rust source")?;
    let mut runs = Vec::new();
    let mut senders = Vec::new();
    for item in &syntax.items {
        match item {
            Item::Impl(item)
                if matches!(item.self_ty.as_ref(), Type::Path(value)
                    if value.path.is_ident("AppServerModelDriver")) =>
            {
                for item in &item.items {
                    if let ImplItem::Fn(method) = item
                        && method.sig.ident == "run_once_with_profile"
                    {
                        runs.push(method);
                    }
                }
            }
            Item::Fn(function) if function.sig.ident == "send_authorized_turn_start" => {
                senders.push(function);
            }
            _ => {}
        }
    }
    let [run] = runs.as_slice() else {
        return Err("expected one actual driver run_once_with_profile");
    };
    let [sender] = senders.as_slice() else {
        return Err("expected one authorized turn-start helper");
    };
    let mut calls = Calls::default();
    calls.visit_block(&run.block);
    if calls.malformed {
        return Err("driver call changed its original receiver, binding or abort token");
    }
    let unique = |wanted| {
        let positions: Vec<_> = calls
            .ordered
            .iter()
            .enumerate()
            .filter_map(|(position, call)| (*call == wanted).then_some(position))
            .collect();
        match positions.as_slice() {
            [position] => Ok(*position),
            _ => Err("required driver call missing or duplicated"),
        }
    };
    let dispatch = unique(Call::Dispatch)?;
    let revalidation = unique(Call::Revalidate)?;
    let entry = unique(Call::Enter)?;
    let start = unique(Call::AuthorizedStart)?;
    let stop = calls
        .ordered
        .iter()
        .enumerate()
        .find_map(|(position, call)| {
            (position > revalidation && *call == Call::Abort).then_some(position)
        })
        .ok_or("failed final-use revalidation has no durable abort")?;
    if !(dispatch < revalidation && revalidation < stop && stop < entry && entry < start) {
        return Err("durable dispatch, final revalidation, abort, entry and send are out of order");
    }
    if calls.ordered.contains(&Call::PhysicalStart) {
        return Err("driver bypasses the authorized turn-start helper");
    }

    let tokens: Vec<_> = sender
        .sig
        .inputs
        .iter()
        .enumerate()
        .filter_map(|(position, argument)| {
            matches!(argument, FnArg::Typed(value)
                if matches!(value.ty.as_ref(), Type::Path(value)
                    if value.path.is_ident("EnteredUseToken")))
            .then_some(position)
        })
        .collect();
    if tokens != [1] {
        return Err("authorized sender must consume its EnteredUseToken by value");
    }
    let mut physical = Calls::default();
    physical.visit_block(&sender.block);
    if physical.malformed || physical.ordered != [Call::PhysicalStart] {
        return Err("authorized sender must perform its one actual TurnStart request");
    }
    let mut all = Calls::default();
    all.visit_file(&syntax);
    if all
        .ordered
        .iter()
        .filter(|call| **call == Call::PhysicalStart)
        .count()
        != 1
    {
        return Err("physical request exists outside the authorized sender");
    }
    Ok(())
}

#[test]
fn actual_call_order_ignores_rustfmt_whitespace_and_comments() {
    let source = include_str!("native_app_server.rs");
    let changed = source.replacen(".prepare(", "\n /* original durable call */ .prepare(\n", 1);
    assert_ne!(changed, source);
    assert_eq!(validate_source(&changed), Ok(()));
}

#[test]
fn comments_and_string_literals_cannot_replace_durable_dispatch() {
    let source = include_str!("native_app_server.rs");
    let changed = source.replacen(".prepare(", ".not_the_durable_dispatch(", 1);
    assert_ne!(changed, source);
    let changed = format!(
        "{changed}\n\
         // control.dispatch_native_with_pre_effect_abort(request_id, dispatch)\n\
         const DECOY: &str = \"control.dispatch_native_with_pre_effect_abort(request_id, dispatch)\";\n"
    );
    assert!(syn::parse_file(&changed).is_ok());
    assert!(validate_source(&changed).is_err());
}

#[test]
fn changed_owner_binding_or_consumed_token_is_rejected() {
    let source = include_str!("native_app_server.rs");
    for (before, after) in [
        (
            "owner.revalidate_cognitive_context(snapshot)",
            "other_owner.revalidate_cognitive_context(snapshot)",
        ),
        (
            "verified_use.enter(&authority_binding)",
            "verified_use.enter(&different_binding)",
        ),
        ("_entered: EnteredUseToken", "_entered: ()"),
    ] {
        let changed = source.replacen(before, after, 1);
        assert_ne!(changed, source);
        assert!(syn::parse_file(&changed).is_ok());
        assert!(validate_source(&changed).is_err());
    }
}

#[test]
fn entry_before_final_revalidation_is_rejected() {
    let source = include_str!("native_app_server.rs");
    let changed = source
        .replacen(
            "owner.revalidate_cognitive_context(snapshot).await",
            "__original_revalidation__()",
            1,
        )
        .replacen(
            "verified_use.enter(&authority_binding)",
            "owner.revalidate_cognitive_context(snapshot).await",
            1,
        )
        .replacen(
            "__original_revalidation__()",
            "verified_use.enter(&authority_binding)",
            1,
        );
    assert_ne!(changed, source);
    assert!(syn::parse_file(&changed).is_ok());
    assert!(validate_source(&changed).is_err());
}

#[test]
fn direct_physical_request_cannot_bypass_entered_use() {
    let source = include_str!("native_app_server.rs");
    let marker = "let mut pre_effect_abort = profile";
    let changed = source.replacen(
        marker,
        &format!(
            "client.request_typed_observed(ClientRequest::TurnStart {{ params: turn_params }}).await?;\n{marker}"
        ),
        1,
    );
    assert_ne!(changed, source);
    assert!(syn::parse_file(&changed).is_ok());
    assert!(validate_source(&changed).is_err());
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Delegation {
    LegacyPrepare,
    RetrievalPrepare,
    LegacyAbort,
    RetrievalAbort,
}

#[derive(Default)]
struct Delegations {
    ordered: Vec<Delegation>,
    malformed: bool,
}

fn direct_owner(expression: &Expr) -> bool {
    matches!(expression, Expr::Try(value)
        if matches!(value.expr.as_ref(), Expr::Call(value)
            if named(&value.func, "direct_control_mut")
                && value.args.len() == 1
                && named(&value.args[0], "control")))
}

impl<'ast> Visit<'ast> for Delegations {
    fn visit_expr_method_call(&mut self, expression: &'ast syn::ExprMethodCall) {
        visit::visit_expr_method_call(self, expression);
        let arguments: Vec<_> = expression.args.iter().collect();
        let contract = match expression.method.to_string().as_str() {
            "dispatch_native_with_pre_effect_abort" => Some((
                Delegation::LegacyPrepare,
                named(&expression.receiver, "control")
                    && arguments.len() == 2
                    && named(arguments[0], "request_id")
                    && named(arguments[1], "dispatch"),
            )),
            "prepare_native_retrieval_dispatch_v1" => Some((
                Delegation::RetrievalPrepare,
                named(&expression.receiver, "control")
                    && arguments.len() == 5
                    && named(arguments[0], "receipt")
                    && matches!(arguments[1], Expr::MethodCall(value)
                        if named(&value.receiver, "observation")
                            && value.method == "intent"
                            && value.args.is_empty())
                    && borrowed(arguments[2], "request", /*mutable*/ false)
                    && borrowed(arguments[3], "reply", /*mutable*/ false)
                    && borrowed(arguments[4], "input", /*mutable*/ false),
            )),
            "abort_native_before_effect" => Some((
                Delegation::LegacyAbort,
                named(&expression.receiver, "control")
                    && arguments.len() == 2
                    && named(arguments[0], "proof")
                    && named(arguments[1], "reason"),
            )),
            "abort_native_retrieval_before_effect_v1" => Some((
                Delegation::RetrievalAbort,
                direct_owner(&expression.receiver)
                    && arguments.len() == 2
                    && named(arguments[0], "proof")
                    && named(arguments[1], "reason"),
            )),
            _ => None,
        };
        if let Some((call, valid)) = contract {
            self.ordered.push(call);
            self.malformed |= !valid;
        }
    }
}

fn validate_lifecycle(source: &str) -> Result<(), &'static str> {
    let syntax = syn::parse_file(source).map_err(|_| "invalid lifecycle Rust source")?;
    let mut prepare = Vec::new();
    let mut abort = Vec::new();
    for item in &syntax.items {
        if let Item::Impl(item) = item
            && matches!(item.self_ty.as_ref(), Type::Path(value)
                if value.qself.is_none()
                    && value.path.segments.len() == 1
                    && value.path.segments[0].ident == "RunProfile")
        {
            for item in &item.items {
                if let ImplItem::Fn(method) = item {
                    if method.sig.ident == "prepare" {
                        prepare.push(method);
                    } else if method.sig.ident == "abort" {
                        abort.push(method);
                    }
                }
            }
        }
    }
    let ([prepare], [abort]) = (prepare.as_slice(), abort.as_slice()) else {
        return Err("expected one original profile prepare and abort");
    };
    let mut preparation = Delegations::default();
    preparation.visit_block(&prepare.block);
    if preparation.malformed
        || preparation.ordered != [Delegation::LegacyPrepare, Delegation::RetrievalPrepare]
    {
        return Err("profile must preserve both original durable dispatch owners and inputs");
    }
    let mut termination = Delegations::default();
    termination.visit_block(&abort.block);
    if termination.malformed
        || termination.ordered != [Delegation::LegacyAbort, Delegation::RetrievalAbort]
    {
        return Err("profile must preserve both original abort tokens and owners");
    }
    let mut all = Delegations::default();
    all.visit_file(&syntax);
    if all.malformed
        || all.ordered
            != [
                Delegation::LegacyPrepare,
                Delegation::RetrievalPrepare,
                Delegation::LegacyAbort,
                Delegation::RetrievalAbort,
            ]
    {
        return Err("lifecycle contains a duplicated or detached dispatch/abort");
    }
    Ok(())
}

#[test]
fn profile_cannot_hide_a_missing_original_dispatch_or_abort() {
    let source = include_str!("native_app_server.rs");
    let lifecycle = include_str!("native_retrieval_execution_lifecycle.rs");
    assert_eq!(validate_sources(source, lifecycle), Ok(()));
    for method in [
        "dispatch_native_with_pre_effect_abort",
        "prepare_native_retrieval_dispatch_v1",
        "abort_native_before_effect",
        "abort_native_retrieval_before_effect_v1",
    ] {
        let changed = lifecycle.replacen(method, "not_the_original_owner_operation", 1);
        assert_ne!(changed, lifecycle);
        assert!(syn::parse_file(&changed).is_ok());
        assert!(validate_sources(source, &changed).is_err());
    }
}

#[test]
fn profile_cannot_replace_the_original_owner_token_or_request() {
    let source = include_str!("native_app_server.rs");
    let lifecycle = include_str!("native_retrieval_execution_lifecycle.rs");
    for (before, after) in [
        (
            "dispatch_native_with_pre_effect_abort(request_id, dispatch)",
            "dispatch_native_with_pre_effect_abort(other_request, dispatch)",
        ),
        (
            "abort_native_before_effect(proof, reason)",
            "abort_native_before_effect(other_proof, reason)",
        ),
        (
            "direct_control_mut(control)",
            "direct_control_mut(other_control)",
        ),
    ] {
        let changed = lifecycle.replace(before, after);
        assert_ne!(changed, lifecycle);
        assert!(syn::parse_file(&changed).is_ok());
        assert!(validate_sources(source, &changed).is_err());
    }
}
