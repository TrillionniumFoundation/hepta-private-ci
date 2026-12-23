"""Freeze public-state text sites first; bind training labels separately afterward."""
from dataclasses import dataclass
import math
import struct

from proposal_types import CONTEXTS, canonical, digest, require, sha, strict_json


def state_words(value):
    require(type(value) is str and len(value) == 128, 'Sixteen F32 state words required')
    raw = bytes.fromhex(value)
    require(raw.hex() == value and all(math.isfinite(x) for x in struct.unpack('<16f', raw)),
            'Canonical finite F32 state words required')
    return raw


@dataclass(frozen=True)
class TextSite:
    context_index: int
    node_index: int
    sign: int
    payload_index: int
    state_f32: bytes
    original_head_sha256: str

    def __post_init__(self):
        require(type(self.context_index) is int and self.context_index in CONTEXTS,
                'Fixed training-context address required')
        require(type(self.node_index) is int and 0 <= self.node_index < 9
                and type(self.sign) is int and self.sign in (-1, 0, 1)
                and type(self.payload_index) is int and 0 <= self.payload_index < 76,
                'Exact public node/head-event indices required')
        require(type(self.state_f32) is bytes and len(self.state_f32) == 64,
                'Immutable sixteen-coordinate F32 state required')
        state_words(self.state_f32.hex())
        sha(self.original_head_sha256)

    def as_dict(self):
        return dict(context_index=self.context_index, node_index=self.node_index,
            sign=self.sign, payload_index=self.payload_index, state_f32_hex=self.state_f32.hex(),
            original_head_sha256=self.original_head_sha256)


@dataclass(frozen=True)
class FrozenTextSites:
    checkpoint_sha256: str
    tree_sha256: tuple
    sites: tuple

    def __post_init__(self):
        sha(self.checkpoint_sha256)
        require(type(self.tree_sha256) is tuple and len(self.tree_sha256) == 8,
                'Eight immutable source-tree identities required')
        for item in self.tree_sha256:
            sha(item)
        require(type(self.sites) is tuple and len(self.sites) == 152
                and all(type(site) is TextSite for site in self.sites), 'Exact immutable 152-site sequence')
        expected = [(0, 0, 0), (0, -1, 4), (0, 1, 13)]
        expected += [(node, sign, 5+9*(node-1)+(sign == 1))
                     for node in range(1, 9) for sign in (-1, 1)]
        for row, context in enumerate(CONTEXTS):
            group = self.sites[19*row:19*(row+1)]
            require(all(site.context_index == context for site in group)
                    and [(site.node_index, site.sign, site.payload_index) for site in group] == expected,
                    'Frozen 19-site root/child event order differs')
            for node in range(9):
                words = [site.state_f32 for site in group if site.node_index == node]
                require(len(set(words)) == 1, 'Same public node must use the same state words')

    def as_dict(self):
        return dict(schema='natural-proposal-frozen-text-sites-v1', checkpoint_sha256=self.checkpoint_sha256,
            context_order=list(CONTEXTS), tree_sha256=list(self.tree_sha256),
            sites_per_context=19, sites=[site.as_dict() for site in self.sites],
            targets_present=False, context_is_training_label_address_not_actor_input=True,
            sign_is_head_innovation_not_actor_input=True)


@dataclass(frozen=True)
class TrainingLabels:
    text_bytes: tuple

    def __post_init__(self):
        require(type(self.text_bytes) is tuple and len(self.text_bytes) == 8,
                'Eight immutable, separately supplied training labels required')
        for raw in self.text_bytes:
            require(type(raw) is bytes and 1 <= len(raw) <= 63, 'Training target must contain 1..63 bytes')
            raw.decode('utf-8', errors='strict')

    def as_dict(self):
        return dict(schema='natural-proposal-training-text-labels-v1', targets_only=True,
            generator_or_actor_input=False, labels=[dict(context_index=context, utf8_hex=raw.hex(),
                bytes=len(raw), sha256=digest(raw)) for context, raw in zip(CONTEXTS, self.text_bytes)])


def collect_text_sites(tree_jsons, checkpoint_sha):
    """Only original public states and head-event provenance enter this function."""
    require(type(tree_jsons) is tuple and len(tree_jsons) == 8, 'Eight original tree JSON byte strings')
    sites, hashes = [], []
    for context, raw in zip(CONTEXTS, tree_jsons):
        record = strict_json(raw)
        require(type(record) is dict and record.get('schema') == 'natural-phase-complete-actual-tree-v1'
                and type(record.get('context_index')) is int and record['context_index'] == context
                and record.get('payloads_fully_saved') is True, 'Original complete ordered training tree')
        nodes, payloads = record['policy_nodes'], record['payloads']
        require(type(nodes) is list and len(nodes) == 9 and type(payloads) is list and len(payloads) == 76,
                'All original node and head occurrences required')
        order = [(0, 0, 0), (0, -1, 4), (0, 1, 13)]
        order += [(node, sign, 5+9*(node-1)+(sign == 1))
                  for node in range(1, 9) for sign in (-1, 1)]
        for node, sign, payload in order:
            require(payloads[payload]['mode'] == 'text', 'Text-head occurrence mapping differs')
            sites.append(TextSite(context, node, sign, payload,
                                  state_words(nodes[node]['state_f32_hex']),
                                  payloads[payload]['head_f32_sha256']))
        hashes.append(digest(raw))
    result = FrozenTextSites(checkpoint_sha, tuple(hashes), tuple(sites))
    require(len(canonical(result.as_dict())) <= 60000, 'Fixed-site namespace capacity exceeded')
    return result


def make_training_labels(context_texts):
    result = TrainingLabels(context_texts)
    require(len(canonical(result.as_dict())) <= 5536, 'Training-label namespace capacity exceeded')
    return result
