"""Explicit finite-graph recorder limits; original recording semantics stay fixed.

This is a new subclass, not a mutation of the frozen legacy Recorder.  The
old constructor initializes every field at its own legal 4096-call cap;
only this instance then receives one of the two preregistered graph caps.
All call/snapshot/record methods and their nonrefund/failure/ACK behavior
are inherited without overrides.  codec_hooks is the original function,
so ordinary and dynamic codecs share the SAME global exclusivity guard.
The outer source admission must pin the complete original module below.
No candidate is invoked at import or by this constructor.
"""
import modal_recording as _original

ORIGINAL_SOURCE_BYTES = 6755
ORIGINAL_SOURCE_SHA256 = 'df6a1168034caa92f344be2316dc3d3545eb3cee86f815cb14cd572310bc495f'
ORIGINAL_CONSTRUCTOR_LIMIT = 4096
ROW_PRIMITIVE_LIMIT = 5376
COMPLETE_CODEC_LIMIT = 12288
ALLOWED_CALL_LIMITS = (ROW_PRIMITIVE_LIMIT, COMPLETE_CODEC_LIMIT)

# These are the same original objects, including the original hook globals.
KEYS = _original.KEYS
cost = _original.cost
codec_hooks = _original.codec_hooks


class Recorder(_original.Recorder):
    def __init__(self, limits, retain, *, max_calls):
        if type(max_calls) is not int or max_calls not in ALLOWED_CALL_LIMITS:
            raise ValueError('Exactly one preregistered dynamic-share recorder cap')
        super().__init__(limits, retain, max_calls=ORIGINAL_CONSTRUCTOR_LIMIT)
        # Public legacy classes, module globals and other instances are untouched.
        self.max_calls = max_calls
