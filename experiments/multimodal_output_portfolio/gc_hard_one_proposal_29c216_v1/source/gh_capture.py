"""Original full sink plus the explicitly new hard-output operation counters."""
from gc_capture import Capture as OriginalCapture

class Capture(OriginalCapture):
    def _keys(self, label, value):
        keys = list(super()._keys(label, value))
        names = {'gh.generated_endpoint': 'complete_N2_forwards',
            'gh.actual_emit:return': 'hard_bundles', 'gh.actual_hard_reward:return': 'hard_rewards',
            'codec.serialize:return': 'codec_serialize', 'codec.decode:return': 'codec_decode',
            'codec.visible:return': 'codec_visible', 'gh.surrogate_terminal.return': 'surrogate_terminal_calls',
            'gh.proposal.return': 'candidate_proposals', 'gh.target_cache.return': 'endpoint_target_releases'}
        if label in names: keys.append(names[label])
        return tuple(keys)
