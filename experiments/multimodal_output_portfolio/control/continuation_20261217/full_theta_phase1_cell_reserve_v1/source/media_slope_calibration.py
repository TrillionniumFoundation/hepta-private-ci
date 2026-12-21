"""Three explicitly charged new contractions against the original rejected R2 direction.

The caller supplies the complete old file after normal read-only pin admission.
This is NEW numerical work in a prospective run, not metadata and not a replay
of any old model/VJP/solver. It forms no checkpoint and no additional candidate.
"""
import hashlib
import torch
import joint_ndu_bundle as joint

P, CHUNK, ROWS = 827123, 4096, (13, 15, 17)
OLD_DIRECTION_SHA256 = "e74b55fd14c67fcfabfd37e7f0342b5908407c5ca8128ce6f10ab881c4d0968f"


class MediaSlopeCalibration:
    def __init__(self, raw, pin, fresh_records, check):
        self.check = check
        check()
        joint.need(type(raw) is bytes and len(raw) == 8*P
                   and pin["bytes"] == len(raw)
                   and pin["sha256"] == OLD_DIRECTION_SHA256
                   and hashlib.sha256(raw).hexdigest() == OLD_DIRECTION_SHA256,
                   "complete unchanged prior nominal direction bytes")
        joint.need(len(fresh_records) == 48, "all new native quality rows already frozen")
        self.direction = torch.frombuffer(bytearray(raw),dtype=torch.float64)
        joint.finite(self.direction,torch.float64,(P,),"all old direction words finite")
        self.sources = []
        for mode, ordinal in zip((1,2,3), ROWS):
            source = fresh_records[ordinal]
            joint.need(source["ordinal"] == ordinal and source["context"] == 2
                       and source["modality"] == mode and source["family"] == "legacy_fixed_cell"
                       and source["file"]["bytes"] == 8*P,
                       "exact new fixed-media derivative identity")
            self.sources.append(dict(source["file"]))
        self.totals = torch.zeros(3,dtype=torch.float64,device="cpu")
        self.next_start, self.blocks = 0, 0
        self.pin = dict(pin)

    def consume(self, start, native_block):
        self.check()
        width = min(CHUNK,P-start)
        joint.need(start == self.next_start and width > 0, "original ordered parameter blocks")
        joint.finite(native_block,torch.float64,(48,width),"full native current gradient block")
        right = self.direction[start:start+width]
        selected = native_block[list(ROWS)]
        block = selected @ right
        joint.finite(block,torch.float64,(3,),"finite three block contractions")
        self.totals.add_(block)
        joint.finite(self.totals,torch.float64,(3,),"ordered 202-block sums")
        self.blocks += 1
        self.next_start += width
        self.check()

    def finish(self):
        self.check()
        joint.need(self.next_start == P and self.blocks == 202,
                   "all and only the complete original parameter stream")
        records = []
        for index, (mode, ordinal) in enumerate(zip((1,2,3),ROWS)):
            records.append(dict(context=2,modality=mode,native_ordinal=ordinal,
                family="legacy_fixed_cell",new_gradient_file=self.sources[index],
                contraction_f64_hex=joint.words(self.totals[index]).hex()))
        return dict(schema="new-fixed-media-slopes-on-original-R2-direction.v1",
            old_direction_sha256=OLD_DIRECTION_SHA256,old_direction_file=self.pin,
            parameter_words=P,blocks=202,last_block_words=3827,
            accumulation="202-original-parameter-blocks-F64",
            new_contraction_count=3,new_F64_scalar_multiply_terms=3*P,
            records=records,new_VJP_calls=0,new_model_calls=0,new_candidate_checkpoints=0,
            represented_dot_is_not_an_exact_neural_derivative=True,
            future_remainder_bound_claimed=False)
