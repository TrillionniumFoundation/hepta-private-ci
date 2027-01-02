"""Exact component order and Q127 numerator, without running the renderer."""
from h36_weight_terminal_v1.common import Meter, need, sha
from .types import BankFamily, RendererArguments, Q, _issue
from .guards import require_attained, remember


def renderer_arguments(evidence, kind, *, work, trace):
    m = Meter(work, trace, (evidence, kind))
    try:
        def admit():
            require_attained(evidence, work)
            family = evidence.session.family
            need(type(family) is BankFamily, "ACTUAL_BANK_WORDS_REQUIRED")
            need(type(kind) is str and kind in ("image", "speech"), "EXACT_RENDER_KIND")
            selected = [row for row in family.words if row.kind == kind]
            need(len(selected) == 1, "EXACT_BANK_WORD_AXIS")
            value = selected[0]
            k = evidence.renderer_numerator0
            need(type(k) is int and 0 <= k <= Q and len(value.outputs) == 2,
                 "TWO_COMPONENT_RENDER_INPUT")
            w0, w1 = evidence.weights
            need(w0+w1 == 1 and Q % w0.denominator == 0
                 and w0.numerator*(Q//w0.denominator) == k, "BOUND_RENDER_NUMERATOR")
            return family, value, k
        family, value, k = m.step("binding", 4096, admit)
        count = 784 if kind == "image" else 4096

        def bind():
            left, right = value.outputs
            need(type(left) is type(right) is bytes
                 and len(left) == len(right) == 4*count, "ALL_REAL_F32_WORDS")
            trace["complete_renderer_inputs"] = (kind, left, right, k)
            return dict(schema="hepta.real-bank-renderer-arguments.v1",
                attained_digest=evidence.digest, family_digest=family.digest,
                binding_digest=family.binding.digest,
                source_owner_run=family.binding.owner_run_id,
                component_digests=family.binding.member_digests,
                kind=kind, count=count, valid_count=value.valid_count,
                numerator0=k, denominator=Q, left_sha256=sha(left),
                right_sha256=sha(right), complete_padding_preserved=True,
                new_model_calls=0, renderer_calls=0, delivery_calls=0,
                actual_owner_admission=None, full_objective_value=None,
                execution_permission="DENY_ALL")
        document = m.step("bank_match", 8*count+1024, bind)
        name = "bank_attained.render-"+kind+".json"
        raw, key = family.journal.record(name, document, 16384, m)

        def finish():
            require_attained(evidence, work)
            out = _issue(RendererArguments, kind=kind, left_raw=value.outputs[0],
                right_raw=value.outputs[1], numerator0=k, record=raw, digest=key)
            trace["provisional"] = out
            trace["work_after_return"] = work.snapshot()
            return out
        out = m.step("point_return", 4096, finish)
        trace["returned"] = True
        return out
    except BaseException as error:
        remember(m, error)
        raise
