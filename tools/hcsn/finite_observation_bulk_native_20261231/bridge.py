"""Bind a complete finite-observation row to the existing exact integer ABI.

This module is a bounded host adapter, not a native qualification, an owner,
or an authentication of caller-supplied retained response bytes.
"""
from dataclasses import dataclass, field
from fractions import Fraction
import re

from ..binary_stopping_field_20261231.finite_observation import LoadedFiniteObservationHead
from ..binary_stopping_field_20261231.field import canonical, identity, integer, pair, strict_json
from ..integer_mass_bellman_20261231.compiler import compile_model
from ..integer_mass_bellman_native_20261231 import layout as L, raw
from . import adapter

SCHEMA = "hepta.finite-observation-bulk-native-binding.v1"
OPERATIONS = ("query", "negative", "positive")


@dataclass(frozen=True)
class BoundRequest:
    """Immutable complete-head membership and ABI request; no current-owner claim."""

    payload: bytes
    expected_head_identity: str
    state: int
    coordinates: tuple
    operation: str = "query"
    _head: object = field(init=False, repr=False)
    _compiled: object = field(init=False, repr=False)
    target: int = field(init=False)
    config: bytes = field(init=False, repr=False)
    query: bytes = field(init=False, repr=False)
    before: bytes = field(init=False, repr=False)

    def __post_init__(self):
        if (type(self.expected_head_identity) is not str
                or re.fullmatch("[0-9a-f]{64}", self.expected_head_identity) is None
                or type(self.coordinates) is not tuple or len(self.coordinates) != 2
                or any(type(x) is not int for x in self.coordinates)
                or type(self.operation) is not str or self.operation not in OPERATIONS):
            raise ValueError("exact head identity, (k,h), and declared operation required")
        head = LoadedFiniteObservationHead(self.payload)
        if head.artifact_identity != self.expected_head_identity:
            raise ValueError("complete finite head identity differs")
        integer(self.state, 0, len(head.rows)-1)
        source = head.rows[self.state]
        if source[:2] != self.coordinates:
            raise ValueError("row index does not identify the requested (k,h)")
        if source[1] > L.HORIZON:
            raise ValueError("selected remaining quota exceeds the existing native horizon")
        target = self.state if self.operation == "query" else head.observe(self.state, self.operation)
        task = strict_json(self.payload)["task"]
        p, c = (Fraction(*task[name]) for name in ("emission_correct", "observation_cost"))
        if (p*L.D).denominator != 1 or not 0 < c <= 1:
            raise ValueError("exact Q16 accuracy and native observation cost in (0,1] required")
        compiled = compile_model(dict(p=str(p), h="0", utility=[["1", "0"], ["0", "1"]],
            actionCost=["0", "0"], observationCost=str(c), discount="1"))
        belief = head.rows[target][2]
        masses = (belief.numerator, belief.denominator-belief.numerator)
        if max(x.bit_length() for x in masses) > compiled.max_initial_mass_bits:
            raise ValueError("posterior mass exceeds the original integer ABI")
        for name, value in (("_head", head), ("_compiled", compiled), ("target", target),
                            ("config", raw.pack_config(compiled)),
                            ("query", raw.pack_query(masses, first=False,
                                                   depth=head.rows[target][1], prune=False)),
                            ("before", raw.pack_output())):
            object.__setattr__(self, name, value)

    def binding(self):
        document = strict_json(self.payload)
        states = [dict(index=i, net_index=self._head.rows[i][0], remaining=self._head.rows[i][1])
                  for i in (self.state, self.target)]
        return dict(schema=SCHEMA, head_identity=self._head.artifact_identity,
            task_identity=document["task_identity"], state_before=states[0], state_after=states[1],
            operation=self.operation, compiled_model_identity=self._compiled.identity,
            config=adapter.identity(self.config), query=adapter.identity(self.query),
            before=adapter.identity(self.before), source_sha256=adapter.SOURCE_SHA,
            image=dict(adapter.IMAGE), phase="ordinary; fixed hidden state, hazard=0",
            prune=False, owner_currentness_verified=False, observation_origin_verified=False,
            physical_deadline_bound=False, production_adoption=False, native_profile_qualified=False)

    @property
    def identity(self):
        return identity(canonical(self.binding()))


def inspect_retained(request, receipt, returned_buffers):
    """Check retained bytes and all <=15 nodes; this does not authenticate their origin."""
    if type(request) is not BoundRequest:
        raise TypeError("exact bound request required")
    code, after = adapter.validate_receipt(receipt, returned_buffers,
                                           request.config, request.query, request.before)
    if code != 0:
        raise ValueError("integer native request did not return success: " + str(code))
    result = raw.parse_output(after)
    head, c = request._head, request._compiled
    start_k, start_h = head.rows[request.target][:2]
    if (result["first"] or result["prune"] or result["depth"] != start_h
            or raw.read32(after, L.OUT_P) != c.p_q16 or raw.read32(after, L.OUT_H) != 0):
        raise ValueError("returned native model, phase or remaining quota differs")
    nodes = {node["index"]: node for node in result["nodes"]}
    if len(nodes) != (1 << (start_h+1))-1:
        raise ValueError("complete unpruned positive-mass subtree required")
    positions = {(row[0], row[1]): i for i, row in enumerate(head.rows)}
    root_belief = head.rows[request.target][2]
    expected_mass = {0: (root_belief.numerator,
                        root_belief.denominator-root_belief.numerator)}
    coordinates = {0: (start_k, start_h)}
    for index in sorted(nodes):
        node, masses = nodes[index], expected_mass[index]
        k, h = coordinates[index]
        row = head.rows[positions[(k, h)]]
        total, scale = sum(masses), c.ordinary_scale[h]
        denominator = c.q_w*scale*total
        if (tuple(node["masses"]) != masses or node["total"] != total
                or node["scale"] != scale or node["first"] != 0 or node["depth"] != h
                or Fraction(masses[0], total) != row[2]
                or Fraction(node["scaled_value"], denominator) != row[5]
                or Fraction(node["best_terminal"], denominator) != max(row[4][:2])
                or node["action"] != row[8]):
            raise ValueError("native node differs from its exact finite-head row")
        terminal = 0 if row[4][0] >= row[4][1] else 1
        offset = L.NODE_BASE+index*L.FRAME_BYTES
        if raw.read32(after, offset+L.FRAME_BEST_ACTION) != terminal:
            raise ValueError("terminal tie does not select the original first action")
        if h == 0:
            if node["reason"] != 2 or node["observation"] or node["observation_upper"]:
                raise ValueError("zero-quota observation is unavailable, not a numeric candidate")
        else:
            if (node["reason"] != (6 if row[8] == 2 else 7)
                    or Fraction(node["observation"], denominator) != row[4][2]
                    or node["observation_upper"] != c.ordinary_observation_bound[h]*total):
                raise ValueError("counterfactual observation or stop-priority tie differs")
            for positive in (0, 1):
                child = 2*index+1+positive
                e0 = c.p_q16 if positive else L.D-c.p_q16
                e1 = L.D-e0
                expected_mass[child] = (masses[0]*L.D*e0, masses[1]*L.D*e1)
                coordinates[child] = (k-1+2*positive, h-1)
    root = nodes[0]
    if result["answer"]["value_denominator"] != c.q_w*root["scale"]:
        raise ValueError("unnormalized Bellman denominator differs")
    denominator = result["answer"]["value_denominator"]*root["total"]
    qs = [Fraction(root["masses"][0], root["total"]),
          Fraction(root["masses"][1], root["total"]),
          Fraction(root["observation"], denominator) if start_h else None]
    return dict(schema=SCHEMA, binding_identity=request.identity, binding=request.binding(),
        returned_output=adapter.identity(after), q=[pair(x) if x is not None else None for x in qs],
        action_mask=[True, True, start_h > 0], action=root["action"],
        value=pair(Fraction(root["scaled_value"], denominator)),
        original_policy_rank=root["rank"], original_child_policy_ranks=root["children"],
        head_observation_children=head.rows[request.target][9],
        checked_nodes=len(nodes), retained_numeric_response_consistent=True,
        execution_origin_authenticated=False, owner_currentness_verified=False,
        native_profile_qualified=False)
