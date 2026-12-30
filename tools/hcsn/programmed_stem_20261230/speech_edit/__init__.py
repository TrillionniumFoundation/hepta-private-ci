"""Offline access to the unchanged parent and two alternative in-memory versions."""
import json
from .edit import HERE, ENGINE, PARENT, DIRECT, TARGETS, check, digest, render

PIN = '764ee2c8ed22fda783ee4eed1942e370480277f7e2cbacf89d04339cf18cd60b'


def ledger():
    path = HERE/'SELECTED.json'
    check(digest(path)==PIN)
    doc = json.loads(path.read_bytes())
    check(tuple(doc['targets'])==TARGETS)
    for file,signature in doc['sources'].items():
        check(digest(ENGINE/file)==signature)
    return doc


class Branch:
    """Single local checkout. Tokens are process-local generation counts."""
    def __init__(self):
        self._versions = {'parent':PARENT,'direct':DIRECT,'selected':tuple(ledger()['selected'])}
        self._name,self._generation = 'parent',0

    @property
    def state(self):
        return self._name,self._generation

    def change(self,expected,to):
        check(type(expected) is tuple and len(expected)==2 and type(expected[1]) is int)
        check(expected==self.state and type(to) is str and to in self._versions)
        check((self._name=='parent') != (to=='parent'))
        ledger()
        self._name,self._generation = to,self._generation+1
        return self.state

    def synthesize(self,digit):
        return render(digit,self._versions[self._name])
