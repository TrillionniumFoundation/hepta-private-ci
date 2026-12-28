"""Explicit function-version bijection; only typed identity fields are rewritten."""
import hashlib
import json

from .native_renewal import require
from .process_reference import fraction, parameters, LOGICAL_SHA
from .qualify_edit_admission import plain
from .semantic_storage import encoded
from .state_router_native_support import bias
from .state_router_session import FunctionalVersion, HybridContract
from fractions import Fraction as F


class IdentityMap:
    def __init__(self, reference, contract):
        require(type(reference) is dict and len(reference["entries"]) == 388
                and hashlib.sha256(encoded(reference)).hexdigest() == LOGICAL_SHA,
                "identity mapping requires complete pinned reference")
        self.reference = json.loads(encoded(reference))
        self.old_contract = HybridContract.identity.fget(contract)
        self.new_contract = contract.identity
        require(self.old_contract != self.new_contract, "parallel execution must have a new identity")
        self.old_to_new, self.old_versions, self.new_versions = {}, {}, {}
        records = [item["data"] for item in reference["entries"] if item["kind"] == "version"]
        require(len(records) == 65, "identity realized version count")
        old_parent = new_parent = None
        for generation, record in enumerate(records):
            require(type(record) is dict and set(record) == {"fields","identity"},
                    "identity complete version registry entry")
            fields = record["fields"]
            require(type(fields) is dict and set(fields) ==
                    {"contract_identity","generation","parent_identity","parameters"}
                    and type(fields["generation"]) is int and fields["generation"] == generation,
                    "identity full version fields")
            value = parameters(fields["parameters"])
            expected = contract.base if generation % 2 == 0 else bias(contract.base,F(1,1024))
            require(value == expected, "identity original registered full parameter schedule")
            old = FunctionalVersion(self.old_contract,generation,old_parent,value)
            new = FunctionalVersion(self.new_contract,generation,new_parent,value)
            require(record["identity"] == old.identity and encoded(fields) == encoded(plain(old)),
                    "identity original complete parent chain")
            self.add(old,new)
            old_parent,new_parent = old.identity,new.identity
        self.main_old_ids = tuple(record["identity"] for record in records)
        probes = [item["data"] for item in reference["entries"] if item["kind"] == "aggregate_probe"]
        require(len(probes) == 1 and fraction(probes[0]["unit"]) == F(3,2048)
                and probes[0]["scheduler"] == "atomic_batch", "identity fixed aggregate probe")
        probe = probes[0]
        require(parameters(probe["pending_parameters"]) == bias(contract.base,F(3,2048)),
                "identity complete first candidate parameters")
        for name, amount in (("first",F(3,2048)),("second",F(3,1024))):
            value = bias(contract.base,amount)
            old = FunctionalVersion(self.old_contract,1,self.main_old_ids[0],value)
            new = FunctionalVersion(self.new_contract,1,self.old_to_new[self.main_old_ids[0]],value)
            require(probe[name]["source_identity"] == self.main_old_ids[0]
                    and probe[name]["candidate_identity"] == old.identity,
                    "identity complete separate candidate")
            self.add(old,new)
        require(len(self.old_to_new) == len(set(self.old_to_new.values())) == 67,
                "identity 65 plus two one-to-one correspondence")
        self.new_to_old = {new:old for old,new in self.old_to_new.items()}
        self.rewrite(self.reference, to_process=True)

    def add(self, old, new):
        require(old.identity not in self.old_versions and new.identity not in self.new_versions,
                "identity duplicate function version")
        require(old.parameters == new.parameters and old.generation == new.generation,
                "identity preserves full function and generation")
        self.old_to_new[old.identity] = new.identity
        self.old_versions[old.identity],self.new_versions[new.identity] = old,new

    def rewrite(self, payload, *, to_process):
        require(type(payload) is dict and set(payload) == set(self.reference)
                and type(payload["entries"]) is list and len(payload["entries"]) == 388,
                "identity full semantic object shape")
        raw = encoded(payload)
        require(len(raw) <= 32*1024*1024, "identity semantic data bound")
        result = json.loads(raw)
        mapping = self.old_to_new if to_process else self.new_to_old
        versions = self.old_versions if to_process else self.new_versions
        target_contract = self.new_contract if to_process else self.old_contract
        seen = []

        def mapped(value, nullable=False):
            if value is None and nullable:
                return None
            require(type(value) is str and value in mapping, "identity unknown typed function reference")
            return mapping[value]

        def snapshot(value):
            require(type(value) is dict, "identity snapshot object")
            value["active"] = mapped(value["active"])
            value["staged"] = mapped(value["staged"], nullable=True)

        def verdict(value):
            require(type(value) is dict, "identity verdict object")
            value["source_identity"] = mapped(value["source_identity"])
            value["candidate_identity"] = mapped(value["candidate_identity"])

        for entry, original in zip(result["entries"],self.reference["entries"]):
            require(type(entry) is dict and set(entry) == {"kind","data"}
                    and entry["kind"] == original["kind"], "identity semantic entry sequence")
            kind, value = entry["kind"],entry["data"]
            require(type(value) is dict, "identity semantic typed data")
            if kind == "version":
                require(set(value) == {"fields","identity"} and value["identity"] in versions,
                        "identity complete realized version")
                version = versions[value["identity"]]
                require(encoded(value["fields"]) == encoded(plain(version)),
                        "identity actual full version fields differ")
                seen.append(value["identity"])
                value["identity"] = mapped(value["identity"])
                value["fields"]["contract_identity"] = target_contract
                value["fields"]["parent_identity"] = mapped(value["fields"]["parent_identity"],nullable=True)
            elif kind == "aggregate_probe":
                verdict(value["first"])
                verdict(value["second"])
            elif kind == "initial":
                snapshot(value["snapshot"])
            elif kind == "stage":
                verdict(value["verdict"])
                snapshot(value["after"])
            elif kind == "prestate_tracking":
                value["logical"] = mapped(value["logical"])
            elif kind == "transition":
                value["logical"],value["executed"] = mapped(value["logical"]),mapped(value["executed"])
            elif kind == "terminal":
                snapshot(value["snapshot"])
            else:
                require(False, "identity unknown semantic entry kind")
        expected = self.main_old_ids if to_process else tuple(self.old_to_new[key] for key in self.main_old_ids)
        require(tuple(seen) == expected, "identity all realized versions exactly once in order")
        return result

    def comparison_fixture(self):
        """Typed transformation of old data for controls; this performs no new trajectory."""
        return self.rewrite(self.reference,to_process=True)

    def compare(self, actual, *, scope):
        require(scope in ("data_control","actual_process_trajectory"), "identity explicit comparison scope")
        normalized = self.rewrite(actual,to_process=False)
        require(encoded(normalized) == encoded(self.reference), "identity complete semantic comparison differs")
        return dict(scope=scope, complete_semantic_entries=388, realized_versions=65,
            separate_probe_candidates=2, compared_function_identities=67,
            all_values_equal_after_typed_identity_mapping=True,
            normalized_logical_sha256=hashlib.sha256(encoded(normalized)).hexdigest(),
            process_logical_sha256=hashlib.sha256(encoded(actual)).hexdigest(),
            raw_JSON_bytes_claimed_equal=False, arbitrary_string_replacement=False,
            mapping=[dict(reference=key,process=value) for key,value in self.old_to_new.items()])
