"""Finite direct comparison arm only; not a new production Cell or owner.

Uses the same task, timestamps, geometry fractions and attempt budget. No model,
selector network, native backend, hidden answer, or fault label is consulted.
"""
from uuid import uuid4
from ..session import Proposal, Outcome


class DirectReference:
    def __init__(self, goal, *, max_attempts, max_age_ns, fractions):
        self.goal, self.max_attempts, self.max_age_ns = goal, max_attempts, max_age_ns
        self.fractions = fractions
        self.session_id = 'direct-' + uuid4().hex
        self.state = (1, 0, 0, 0)
        self.output = ('observe',)
        self.attempts = 0
        self.pending = None
        self.last_frame = None
        self.last_time = -1
        self.last_revision = -1

    def _time(self, now):
        if type(now) is not int or now < self.last_time:
            raise ValueError('nonmonotone reference time')

    def observe(self, frame, *, now_ns):
        self._time(now_ns)
        if frame.observed_ns > now_ns or frame.revision < self.last_revision:
            raise ValueError('future or old reference frame')
        if self.last_frame is not None and frame.revision == self.last_frame.revision and frame != self.last_frame:
            raise ValueError('changed reference frame at the same revision')
        proposal = None
        self.output = ()
        if self.state[2] or self.state[3]:
            pass
        elif self.pending is not None:
            self.output = ('verify',)
        elif now_ns - frame.observed_ns > self.max_age_ns:
            self.output = ('wait',)
        else:
            nodes = [n for n in frame.nodes if n.role == self.goal.role and n.label == self.goal.label
                     and n.visible and n.enabled and 0 <= n.bounds[0] < n.bounds[2] <= frame.width
                     and 0 <= n.bounds[1] < n.bounds[3] <= frame.height]
            if len(nodes) != 1:
                self.output = ('wait',) if nodes else ('observe',)
            elif self.attempts >= self.max_attempts:
                self.state = (0, 0, 0, 1)
                self.output = ('stop',)
            else:
                n = nodes[0]
                x0, y0, x1, y1 = n.bounds
                fx, fy = self.fractions
                point = ((1-fx)*x0+fx*x1, (1-fy)*y0+fy*y1)
                self.attempts += 1
                proposal = Proposal(self.session_id, 'direct-reference', self.attempts, frame, n, point)
                self.pending = proposal
                self.state = (1, 1, 0, 0)
                self.output = ('act',)
        self.last_frame, self.last_revision, self.last_time = frame, frame.revision, now_ns
        return proposal

    def revalidate(self, proposal, frame, *, now_ns):
        self._time(now_ns)
        if (proposal != self.pending or proposal.session_id != self.session_id
                or proposal.frame != frame or frame != self.last_frame
                or frame.revision != self.last_revision or frame.observed_ns > now_ns
                or now_ns-frame.observed_ns > self.max_age_ns):
            raise ValueError('expired or mismatched direct proposal')
        self.last_time = now_ns
        return proposal

    def feedback(self, proposal, outcome, *, observed_revision, now_ns):
        self._time(now_ns)
        if proposal != self.pending or observed_revision <= proposal.frame.revision or observed_revision < self.last_revision:
            raise ValueError('wrong direct feedback')
        if outcome is Outcome.POSTCONDITION_OBSERVED:
            self.state, self.output = (0, 0, 1, 0), ('complete',)
        elif outcome is Outcome.NO_EFFECT_CONFIRMED:
            self.state, self.output = (1, 0, 0, 0), ('observe',)
        elif outcome is Outcome.EFFECT_UNCERTAIN:
            self.state, self.output = (0, 0, 0, 1), ('stop',)
        else:
            raise ValueError('typed direct outcome required')
        self.pending = None
        self.last_revision, self.last_time = observed_revision, now_ns
