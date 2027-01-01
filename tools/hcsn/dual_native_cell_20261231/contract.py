"""Typed shared genome and distinct expression/state identities for a narrow Cell bridge."""
import json
import struct
from pathlib import Path
from tools.hcsn.clock_memory_20261231.model import Gene, Memory, restore_gene
from tools.hcsn.clock_memory_native_20261231 import raw as memory_raw
from tools.hcsn.lattice_stopping_20261231 import weights
from tools.hcsn.lattice_stopping_native_20261231 import raw as stopping_raw
from .common import canonical, decode, digest, identifier, integer, sha


STATE_SCHEMA = "hepta.dual-native-cell-state.v1"
EXPRESSION_SCHEMA = "hepta.dual-native-cell-expression.v1"


class Catalog:
    def __init__(self, gene_bytes, head_bytes):
        if type(gene_bytes) is not bytes or len(gene_bytes) > 16384:
            raise ValueError("bounded full memory gene required")
        self.gene = restore_gene(gene_bytes, expected_identity=sha(gene_bytes))
        if (self.gene.slots, self.gene.channels) != (2, 1):
            raise ValueError("this composition freezes two slots and one signed channel")
        if type(head_bytes) is not tuple or len(head_bytes) != 2:
            raise ValueError("both complete immutable head genes required")
        self.heads = tuple(weights.load_head(raw) for raw in head_bytes)
        if [(x.cost_numerator, x.cost_denominator) for x in self.heads] != [(1, 64), (1, 37)]:
            raise ValueError("fixed distinct objective profiles required")
        docs = [json.loads(raw) for raw in head_bytes]
        for key in ("dynamics", "initial_domain", "actions", "children", "action_labels", "tie_rule"):
            if canonical(docs[0][key]) != canonical(docs[1][key]):
                raise ValueError("differentiation cannot change the common state or transition domain")
        self.core = sha(canonical(dict(memory_gene=self.gene.identity,
            dynamics=docs[0]["dynamics"], initial_domain=docs[0]["initial_domain"],
            actions=docs[0]["actions"], children=docs[0]["children"],
            observation="signed exact integer -1 or +1; tick equals inherited observation count")))
        self.document = dict(schema="hepta.dual-native-cell-genome.v1",
            memory_gene_hex=gene_bytes.hex(), stopping_head_hex=[raw.hex() for raw in head_bytes],
            shared_state_core=self.core, genotype_is_immutable=True)
        self.identity = sha(canonical(self.document))
        self.expressions = {}
        for head, doc in zip(self.heads, docs):
            expression = dict(schema=EXPRESSION_SCHEMA, genome=self.identity, shared_state_core=self.core,
                memory_gene=self.gene.identity, stopping_head=head.identity,
                objective=sha(canonical(doc["objective"])))
            key = sha(canonical(expression))
            self.expressions[key] = (head, expression)
        self.base_expression, self.differentiated_expression = self.expressions

    def expression(self, key):
        digest(key)
        if key not in self.expressions:
            raise ValueError("expression outside immutable genome")
        return self.expressions[key]

    def initial(self):
        return canonical(dict(schema=STATE_SCHEMA, shared_state_core=self.core,
            cursor=0, memory_hex=memory_raw.state_bytes(Memory(self.gene)).hex(), stopping_state=3))

    def state(self, raw):
        state = decode(raw, 4096)
        if type(state) is not dict or set(state) != {"schema", "shared_state_core", "cursor",
                                                    "memory_hex", "stopping_state"}:
            raise ValueError("complete numerical state envelope required")
        if state["schema"] != STATE_SCHEMA or state["shared_state_core"] != self.core:
            raise ValueError("state core differs")
        cursor = integer(state["cursor"], 0, 2**63-1)
        index = integer(state["stopping_state"], 0, 8)
        data = state["memory_hex"]
        if type(data) is not str or len(data) != 2*(96+2*36):
            raise ValueError("complete bounded memory state hex required")
        binary = bytes.fromhex(data)
        if binary.hex() != data:
            raise ValueError("canonical state hex required")
        memory = memory_raw.decode_state(self.gene, binary)
        if len(memory.rows) != min(cursor, 2) or memory.cursor != (cursor-1 if cursor else None):
            raise ValueError("clock and complete numerical frontier disagree")
        if cursor == 0 and raw != self.initial():
            raise ValueError("canonical genesis required")
        return state, memory

    def observe_input(self, raw, event):
        state, memory = self.state(raw)
        if type(event) is not dict or set(event) != {"source", "clock", "tick", "value"}:
            raise ValueError("complete declared observation record required")
        identifier(event["source"])
        if event["clock"] != self.gene.clock:
            raise ValueError("observation clock differs")
        integer(event["tick"], 0, 2**63-2)
        if event["tick"] != state["cursor"]:
            raise ValueError("event is not the exact next inherited observation")
        if type(event["value"]) is not int or event["value"] not in (-1, 1):
            raise ValueError("exact signed observation required")
        if weights.ACTIONS[state["stopping_state"]] != 2:
            raise ValueError("terminal Cell cannot consume another observation")
        return state, memory

    def memory_request(self, raw, event, event_id):
        state, memory = self.observe_input(raw, event)
        digest(event_id)
        return (memory_raw.config_bytes(self.gene),
                memory_raw.input_bytes(memory, event["tick"], (event["value"],), event_id,
                                       expected_state=memory.identity),
                memory_raw.state_bytes(memory))

    def stopping_request(self, expression, raw, sign=None):
        state, memory = self.state(raw)
        head = self.expression(expression)[0]
        operation = 0 if sign is None else 1 if sign == -1 else 2
        if sign is not None and (type(sign) is not int or sign not in (-1, 1)):
            raise ValueError("exact signed event required")
        return stopping_raw.pack_input(head, state["stopping_state"], operation), stopping_raw.pack_output()

    def validate_stopping(self, expression, before, after, sign=None):
        payload, blank = self.stopping_request(expression, before, sign)
        answer = stopping_raw.decode_output(after)
        old = self.state(before)[0]["stopping_state"]
        operation = 0 if sign is None else 1 if sign == -1 else 2
        if answer["state_before"] != old or answer["operation"] != operation:
            raise ValueError("stopping response belongs to another numerical frontier")
        row = 48+64*answer["state_after"]
        value = [struct.unpack_from("<Q", payload, row+40)[0], struct.unpack_from("<Q", payload, 32)[0]]
        if answer["value"] != value:
            raise ValueError("response value differs from the complete selected head weights")
        return answer

    def observe_result(self, expression, before, event, event_id, memory_after, stop_after):
        old, memory = self.observe_input(before, event)
        after_memory = memory_raw.decode_state(self.gene, memory_after)
        rows = [(r.tick, r.values, r.event) for r in after_memory.rows]
        expected = [(event["tick"], (event["value"],), event_id)]
        expected.extend((r.tick, r.values, r.event) for r in memory.rows[:1])
        if rows != expected:
            raise ValueError("returned memory bytes do not retain exactly the actual supplied event and tail")
        answer = self.validate_stopping(expression, before, stop_after, event["value"])
        return canonical(dict(schema=STATE_SCHEMA, shared_state_core=self.core,
            cursor=old["cursor"]+1, memory_hex=memory_after.hex(), stopping_state=answer["state_after"]))

    def cost(self, expression):
        head = self.expression(expression)[0]
        return [head.cost_numerator, head.cost_denominator]
