"""Use the same explicit local grant checks and change only the selected report encoding."""
import sys
from unittest.mock import patch

from stream_owner import require
from ..capacity import endpoint
from ..capacity.policy import policy
from ..inventory.endpoint import Receiver
from .rank import receipt, verify


class Client(endpoint.Client):
    def attach(self, info):
        require(info["mode"] in ("U", "J") and info["retry"] == 0, "fixed-length profile")
        state = policy(info["domain"], info["arm"])
        result = Receiver.attach(self, dict(info, arm=state.arm))
        self.state, self.mode, self.retry = state, info["mode"], False
        return result


if __name__ == "__main__":
    # Module-local function selection only. The receiver and all consent checks run unchanged.
    with patch.object(endpoint, "receipt", receipt), patch.object(endpoint, "verify", verify):
        Client(sys.argv[1]).run()
