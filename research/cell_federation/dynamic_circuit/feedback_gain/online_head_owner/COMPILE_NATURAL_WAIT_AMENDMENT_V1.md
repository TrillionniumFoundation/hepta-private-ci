# Natural compiler waiting amendment V1

The first compile source plan V1 was prepared but never compiled or invoked.
It used the original ac2b299d… owned-process helper, whose timeout and exception
cleanup send process-group signals. That is unsuitable for the repository's
natural-completion Rust workflow. The original source, protocol and source
archive remain unchanged in their historical commits and plan directory.

The new helper is a separately committed module. It uses wait4 for the exact
owned PID and records raw status, usage, output and persistence failures.
Its 600/660-second budgets change qualification status only. It never signals,
kills or restarts Cargo, rustc, or the enclosing Python wrapper. On a known
live child after an exception it keeps waiting naturally; an unobservable PID
is retained as unresolved and cannot be presented as a successful completion.

prepare_leaf_v1.py now copies this exact helper from commit
36c67d771996091d5a9f3251a7ed8774c0dc7408 and records its source and content.
compile_leaf_v1.py and run_build_v1.py bind that same content. No native Rust,
owner, artifact, scientific threshold or future prediction budget is changed.

The H tool's actual validator rejected explicit integer timeout 0 in the
independent Git-delivery workflow, despite its published schema allowing it.
The new compile START omits that optional field and verifies the actual
normalised request before compiling. Missing/None or integer zero is allowed;
any nonzero default is a local refusal. The current actual supervisor source
and exec-replaced child identity are also bound and retained. This uses the
documented optional parameter, does not alter service settings or access
controls, and makes no claim about cancellation or host failure.

V2 preparation is a new source-only directory and archive. The original V1
START is not invoked. The final natural-wait source/command/closure must pass
independent root review before the one compilation request.
