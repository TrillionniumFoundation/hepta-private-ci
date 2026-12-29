"""Emit a declared heads-only slice or the complete finite-window reverse program."""
from pathlib import Path
import sys
from full_contract import *
from assembly import Assembly
from primitives import primitives,channel_scalar
from low_rms import wide_math
from array_ops import arrays
from validation import validation
from generate_hia import layer,forward
from full_affine import emit_affine
from full_heads import emit_heads
from full_pipeline import emit_pipeline,emit_entry

def generate(scope='all'):
    if scope not in ('heads','all'):raise ValueError('unknown reverse scope')
    a=Assembly();a.lines[0]='hia-asm.v1 hepta.hia.program.v9 hcsn_'+scope+'_credit_q40_v1'
    primitives(a);wide_math(a);channel_scalar(a);arrays(a);validation(a);layer(a);forward(a)
    emit_affine(a);emit_heads(a)
    if scope=='all':
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'eligibility_v1'))
        from credit_derivatives import emit_partials
        from full_rms import emit_rms
        from full_reverse import emit_reverse
        emit_partials(a);emit_rms(a);emit_reverse(a)
    emit_pipeline(a,scope);emit_entry(a,scope)
    return '\n'.join(a.lines)+'\n'
