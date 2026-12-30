"""New controller role bound; original tensor shapes and tree encoding arithmetic."""
from shared_capture_copy_retained_v1.retained_contract import (
    MAX_BLOB,MAX_DEPTH,MAX_NODES,SHAPES,Envelope,Unsupported,exact_int,hex_digest,
    canonical,digest,plan_actions,stage_envelopes,envelope as original_envelope)

def envelope(role,image_mode=None,image_index=0,video_index=0,stopped=False):
    if role=="controller":return Envelope(role,(),98304)
    if role=="decision":raise Unsupported("no decision member in the new three-member profile")
    return original_envelope(role,image_mode,image_index,video_index,stopped)
