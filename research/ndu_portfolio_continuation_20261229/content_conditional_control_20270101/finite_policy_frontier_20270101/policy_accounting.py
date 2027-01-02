"""Bounded policy construction and calls to unchanged point/interval backends."""
from dataclasses import dataclass, asdict
from exact_law import Work
from interval_law import ChainWork

MAX_NODES=16
MAX_ACTIONS=4
MAX_MARKS=4
MAX_NODE_CANDIDATES=64
MAX_INSTANCE_COMBINATIONS=128
MAX_RATIONAL_BITS=4096


@dataclass
class PolicyWork:
    admission_attempts: int = 0
    admitted_instances: int = 0
    structural_nodes: int = 0
    structural_actions: int = 0
    admission_word_conversions: int = 0
    rational_leaf_checks: int = 0
    raw_combinations: int = 0
    witness_assignment_checks: int = 0
    incompatible_combinations: int = 0
    compatible_candidate_plans: int = 0
    leaf_plans: int = 0
    child_midpoint_conversions: int = 0
    proposal_requests: int = 0
    enclosure_requests: int = 0
    accepted_candidates: int = 0
    shadow_attempts: int = 0
    shadow_word_conversions: int = 0
    shadow_atom_terms: int = 0
    exact_value_shadows: int = 0
    exact_tangent_shadows: int = 0
    declined_value_shadows: int = 0
    exact_shadow_containment_checks: int = 0
    root_selection_calls: int = 0
    rational_square_witnesses: int = 0
    admission_seconds: float = 0.0
    planning_seconds: float = 0.0
    evaluation_seconds: float = 0.0
    shadow_seconds: float = 0.0
    selection_seconds: float = 0.0


class PolicyBound(ArithmeticError):
    pass


class Budget:
    def __init__(self,root_cap=128,combination_cap=128):
        if (type(root_cap) is not int or type(combination_cap) is not int
                or not 1<=root_cap<=128 or not 1<=combination_cap<=640):
            raise ValueError("finite root and combination caps")
        self.root_cap=root_cap
        self.combination_cap=combination_cap
        self.reserved_roots=0
        self.work=PolicyWork()
        self.point=Work()
        self.chain=ChainWork()

    def combination(self):
        if self.work.raw_combinations>=self.combination_cap:
            raise PolicyBound("global_combination_cap")
        self.work.raw_combinations+=1

    def reserve(self,count):
        if type(count) is not int or count<0 or self.reserved_roots+count>self.root_cap:
            raise PolicyBound("global_proposal_and_enclosure_reservation_cap")
        self.reserved_roots+=count

    def proposal(self):
        if self.work.proposal_requests>=self.reserved_roots:
            raise PolicyBound("proposal_call_without_reserved_capacity")
        self.work.proposal_requests+=1

    def enclosure(self):
        if self.work.enclosure_requests>=self.reserved_roots:
            raise PolicyBound("enclosure_call_without_reserved_capacity")
        self.work.enclosure_requests+=1

    def record(self):
        return {"policy":asdict(self.work),"point_backend":asdict(self.point),
            "interval_backend":asdict(self.chain),"reserved_roots":self.reserved_roots,
            "caps":{"proposal_calls":self.root_cap,"enclosure_calls":self.root_cap,
                    "raw_combinations":self.combination_cap},
            "unfinished_point_root_attempts":self.point.root_attempts
                -self.point.accepted_roots-self.point.rejected_roots}
