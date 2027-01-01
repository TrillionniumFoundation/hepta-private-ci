"""Only this small data-only handle is supplied to an inference actor.

Trusted-process API, not a sandbox against reflection, hostile native code or
mutation of Python modules. No Tensor/model/callback is an accepted public value.
"""
from owned_epoch_core import _Epoch
from owned_epoch_support import Reply, freeze, need


class OwnedGeneration:
    __slots__ = ("__epoch",)

    def __init__(self, epoch):
        need(type(epoch) is _Epoch, "internally constructed exact private owner")
        self.__epoch = epoch

    def observation(self):
        return self.__epoch.dispatch("observe")

    def tick(self, image_address=None, speech_address=None):
        return self.__epoch.dispatch("tick", (image_address, speech_address))

    def close(self):
        return self.__epoch.dispatch("close")

    def replace_checkpoint(self):
        return self.__epoch.dispatch("replace_checkpoint")

    def closed_evidence(self):
        """Private artifact transport, after closing; still immutable bytes only."""
        return self.__epoch.audit()

    def admission(self):
        epoch = self.__epoch
        return Reply(epoch._phase, None, freeze(epoch._retained["first_error"]))


def open_owned_generation(repo, inputs, original_binding):
    """The caller supplies only paths and original immutable input bytes.

    Construction and full restore occur inside the owner. There is no borrowed
    Tensor or model, mutable actor callback, optimizer, or parameter update port.
    """
    return OwnedGeneration(_Epoch(repo, inputs, original_binding))
