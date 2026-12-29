"""Exact encoded payload hold with explicit lineage; no authentication claim."""

from dataclasses import asdict, dataclass
import hashlib
import json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


@dataclass(frozen=True)
class MemoryIdentity:
    scope: str
    session: str
    artifact: str
    codec: str
    objective: str
    source_frontier: str
    generation: int
    writer_epoch: int

    def validate(self):
        if any(not isinstance(v, str) or not v or len(v) > 128
               for v in (self.scope, self.session, self.artifact, self.codec,
                         self.objective, self.source_frontier)):
            raise ValueError('invalid identity text')
        if any(type(v) is not int or not 1 <= v < 2**64
               for v in (self.generation, self.writer_epoch)):
            raise ValueError('invalid identity generation or epoch')


@dataclass(frozen=True)
class Checkpoint:
    identity: MemoryIdentity
    sequence: int
    monotonic_micros: int
    payload_q12: tuple
    valid: tuple
    predecessor: str
    event_digest: str
    digest: str

    def body(self):
        row = asdict(self)
        row.pop('digest')
        return row


class WriteHoldMemory:
    """Trusted caller selects writes; validates numeric and lineage contracts."""

    def __init__(self, identity):
        identity.validate()
        self.identity = identity
        self.checkpoint = None

    def restore(self, checkpoint):
        self._validate_prior(checkpoint)
        self.checkpoint = checkpoint

    def _validate_prior(self, prior):
        if (prior.identity != self.identity or prior.digest != digest(prior.body())
                or len(prior.payload_q12) != 2 or len(prior.valid) != 2
                or any(type(v) is not int or not -4096 <= v <= 4096 for v in prior.payload_q12)
                or any(type(v) is not bool for v in prior.valid)
                or any(not f and v != 0 for v, f in zip(prior.payload_q12, prior.valid))
                or type(prior.sequence) is not int or not 1 <= prior.sequence < 2**64
                or type(prior.monotonic_micros) is not int or not 1 <= prior.monotonic_micros < 2**64):
            raise ValueError('checkpoint identity, payload, sequence or integrity mismatch')

    def step(self, *, identity, sequence, monotonic_micros, predecessor,
             event_digest, operation, address=None, payload_q12=None):
        prior = self.checkpoint
        if prior is not None:
            self._validate_prior(prior)
        if (identity != self.identity or type(sequence) is not int
                or sequence != (1 if prior is None else prior.sequence + 1)
                or not 1 <= sequence < 2**64 or type(monotonic_micros) is not int
                or not (0 if prior is None else prior.monotonic_micros) < monotonic_micros < 2**64
                or predecessor != ('0' * 64 if prior is None else prior.digest)
                or not isinstance(event_digest, str) or len(event_digest) != 64
                or any(c not in '0123456789abcdef' for c in event_digest)):
            raise ValueError('event lineage mismatch')
        payload = (0, 0) if prior is None else prior.payload_q12
        valid = (False, False) if prior is None else prior.valid
        if operation == 'write':
            if (type(address) is not int or address not in (0, 1)
                    or type(payload_q12) is not int or not -4096 <= payload_q12 <= 4096):
                raise ValueError('invalid write address or encoded payload')
            values, flags = list(payload), list(valid)
            values[address], flags[address] = payload_q12, True
            payload, valid = tuple(values), tuple(flags)
        elif operation == 'hold':
            if address is not None or payload_q12 is not None:
                raise ValueError('hold has no replacement payload')
            # Identity branch: no arithmetic or conversion of payload/valid bits.
        else:
            raise ValueError('explicit write/hold required; reset opens a new session')
        candidate = Checkpoint(identity, sequence, monotonic_micros, payload, valid,
                               predecessor, event_digest, '')
        candidate = Checkpoint(**{**candidate.__dict__, 'digest': digest(candidate.body())})
        self.checkpoint = candidate
        return candidate

    def read(self, identity, address):
        if identity != self.identity or type(address) is not int or address not in (0, 1):
            raise ValueError('read identity or address mismatch')
        if self.checkpoint is None or not self.checkpoint.valid[address]:
            raise ValueError('uninitialized address')
        self._validate_prior(self.checkpoint)
        return self.checkpoint.payload_q12[address]
