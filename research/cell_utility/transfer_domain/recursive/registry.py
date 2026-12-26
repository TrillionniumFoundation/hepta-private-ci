"""Local per-adapter translation. Caller owns and validates the semantic mapping."""
import re
from types import MappingProxyType

from .fit import require

NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,255}")


class Registry:
    """A frozen copy of a bijection per namespace, with no discovery or action interface."""

    __slots__ = ("_source","_forward","_backward")

    def __init__(self,namespace,pairs):
        self._check(namespace)
        forward,backward = {},{}
        for original,alias in pairs:
            self._check(original)
            self._check(alias)
            require(original not in forward and alias not in backward,"ambiguous declaration")
            forward[original],backward[alias] = alias,original
        require(forward,"empty declaration")
        self._source = namespace
        self._forward = MappingProxyType(forward)
        self._backward = MappingProxyType(backward)

    @staticmethod
    def _check(name):
        require(type(name) is str and NAME.fullmatch(name),"invalid tool identifier")

    def _lookup(self,namespace,name,mapping):
        self._check(namespace)
        self._check(name)
        require(self._source==namespace and name in mapping,"unregistered mapping")
        return mapping[name]

    def alias(self,namespace,original):
        return self._lookup(namespace,original,self._forward)

    def resolve(self,namespace,observed):
        return self._lookup(namespace,observed,self._backward)
