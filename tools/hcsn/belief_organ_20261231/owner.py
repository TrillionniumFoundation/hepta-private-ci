"""A fixed model-mixture organ over actual persisted child-cell leases."""
import json
from pathlib import Path

import numpy as np

from ..persistent_belief_cell_20261231.owner import BeliefOwner, BoundBelief
from ..persistent_belief_cell_20261231.owner import OWNER_RUNTIME_ID, canonical, sha
from ..numeric_belief_20261231.model import log_total

SCHEMA = "hepta.belief-mixture-organ.v1"
RUNTIME = sha(Path(__file__).read_bytes()+OWNER_RUNTIME_ID.encode())


class OrganOwner(BeliefOwner):
    """One observation commits all child states and global mixture mass together."""

    def __init__(self, path):
        super().__init__(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS belief_organs(
              id TEXT PRIMARY KEY, specification BLOB NOT NULL, specification_sha TEXT NOT NULL,
              state BLOB NOT NULL, state_sha TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS belief_organ_events(
              organ TEXT NOT NULL REFERENCES belief_organs(id), seq INTEGER NOT NULL,
              observation INTEGER NOT NULL, result BLOB NOT NULL, result_sha TEXT NOT NULL,
              PRIMARY KEY(organ,seq));
        """)

    def create(self, organ, members, prior):
        """Directly author a fixed prior and create independent child cells at genesis."""
        if not isinstance(organ, str) or not 1 <= len(organ) <= 128:
            raise ValueError("bounded organ identifier required")
        members = tuple(members)
        if not 2 <= len(members) <= 8:
            raise ValueError("two to eight explicit child models required")
        roles = tuple(role for role, model in members)
        if (any(not isinstance(role, str) or not 1 <= len(role) <= 64 for role in roles)
                or len(set(roles)) != len(roles)):
            raise ValueError("distinct bounded role names required")
        if (not isinstance(prior, np.ndarray) or prior.dtype != np.dtype("<f4")
                or prior.shape != (len(members),) or not np.isfinite(prior).all()
                or np.any(prior <= 0) or abs(prior.astype(np.float64).sum()-1) > 1e-12):
            raise ValueError("positive normalized exact F32 prior required")
        children = []
        with self.transaction():
            for slot, (role, supplied) in enumerate(members):
                model = BoundBelief(supplied)
                bank = getattr(model.model, "bank", model.model)
                readout = np.zeros_like(bank.readout)
                readout[0, ::2], readout[1, 1::2] = 1, 1
                if not np.array_equal(bank.readout, readout):
                    raise ValueError("children must describe the same binary latent readout")
                cell, session = organ+"/cell/"+str(slot), organ+"/lease/"+str(slot)
                self._put_model(model)
                self.db.execute("INSERT INTO cells VALUES(?,?,?,?)", (cell, role, 0, model.identity))
                self.db.execute("INSERT INTO lineage VALUES(?,?,?,?)",
                                (cell, 0, model.identity, "authored-organ-member"))
                self._create_session(session, cell, 0, model.identity, model.initial())
                children.append(dict(cell=cell, session=session, role=role, model=model.identity,
                                     runtime=model.runtime_id, epoch=0))
            spec = dict(schema=SCHEMA, organ=organ, runtime=RUNTIME, owner_runtime=OWNER_RUNTIME_ID,
                        children=children, prior_f32_hex=prior.tobytes().hex(),
                        latent_order=["plus", "minus"], mechanism="fixed latent model choice")
            raw_spec = canonical(spec)
            state = dict(cursor=0, log_weights=np.log(prior.astype(np.float64)).tolist(),
                         child_commits=[self._frontier_commit(c["session"], 0) for c in children],
                         cumulative_log_evidence=0.,
                         previous=sha(canonical(["genesis", sha(raw_spec)])))
            raw_state = canonical(state)
            self.db.execute("INSERT INTO belief_organs VALUES(?,?,?,?,?)",
                            (organ, raw_spec, sha(raw_spec), raw_state, sha(raw_state)))
        return sha(raw_spec)

    @staticmethod
    def _state_digest(state):
        return sha(canonical({k: v for k, v in state.items() if k != "previous"}))

    @staticmethod
    def _probabilities(value, size):
        probabilities = np.asarray(value, dtype=np.float64)
        if (probabilities.shape != (size,) or not np.isfinite(probabilities).all()
                or np.any(probabilities < 0) or np.any(probabilities > 1)
                or abs(probabilities.sum()-1) > 1e-12):
            raise ValueError("invalid organ receipt probabilities")
        return probabilities

    def _receipt(self, organ, sequence, spec, *, include_children=False):
        row = self.db.execute("SELECT observation,result,result_sha FROM belief_organ_events "
                              "WHERE organ=? AND seq=?", (organ, sequence)).fetchone()
        if row is None or sha(row[1]) != row[2]:
            raise ValueError("organ event missing or changed")
        result = json.loads(row[1])
        if (type(result) is not dict or set(result) != {
                "schema", "organ", "sequence", "observation", "input_sha", "runtime",
                "specification_sha", "state_sha", "child_commits", "previous", "values",
                "model_weights", "evidence", "cumulative_log_evidence", "commit"}
                or result["schema"] != SCHEMA or type(result["sequence"]) is not int
                or type(result["observation"]) is not int):
            raise ValueError("organ receipt schema identity mismatch")
        body = {k: v for k, v in result.items() if k != "commit"}
        if (row[1] != canonical(result) or result["commit"] != sha(canonical(body))
                or type(row[0]) is not int or row[0] not in (-1, 1)
                or (result["organ"], result["sequence"], result["observation"],
                    result["specification_sha"], result["runtime"])
                != (organ, sequence, row[0], sha(canonical(spec)), RUNTIME)
                or result["input_sha"] != sha(canonical(row[0]))):
            raise ValueError("organ receipt identity mismatch")
        self._probabilities(result["values"], 2)
        self._probabilities(result["model_weights"], len(spec["children"]))
        if (type(result["evidence"]) not in (float, int)
                or not np.isfinite(result["evidence"]) or not 0 < result["evidence"] <= 1+1e-12
                or type(result["cumulative_log_evidence"]) not in (float, int)
                or not np.isfinite(result["cumulative_log_evidence"])
                or result["cumulative_log_evidence"] > 1e-12):
            raise ValueError("invalid organ receipt evidence")
        expected, child_results = [], []
        for child in spec["children"]:
            expected.append(self._frontier_commit(child["session"], sequence+1))
            encoded = self.db.execute("SELECT result FROM events WHERE session=? AND seq=?",
                                      (child["session"], sequence)).fetchone()[0]
            child_result = json.loads(encoded)
            if (child_result["input_sha"] != result["input_sha"]
                    or child_result["runtime"] != child["runtime"]
                    or child_result["model"] != child["model"]):
                raise ValueError("organ/child input or pinned model identity mismatch")
            self._probabilities(child_result["values"], 2)
            if (type(child_result["evidence"]) not in (float, int)
                    or not np.isfinite(child_result["evidence"])
                    or not 0 < child_result["evidence"] <= 1+1e-12):
                raise ValueError("invalid child receipt evidence")
            child_results.append(child_result)
        if result["child_commits"] != expected:
            raise ValueError("organ child receipt mismatch")
        return (result, child_results) if include_children else result

    def _audit_history(self, spec, cursor, prior):
        """Rebuild fixed-mixture mass from the complete retained child receipts.

        Ordinary hashes identify bytes; they are not authentication. This audit
        checks the independent organ/child bindings and every retained link, not
        merely the self-checksum of whichever historical row is being retried.
        The prototype deliberately pays O(children * retained events) per read.
        """
        organ = spec["organ"]
        count, first, last = self.db.execute(
            "SELECT COUNT(*),MIN(seq),MAX(seq) FROM belief_organ_events WHERE organ=?",
            (organ,)).fetchone()
        if count != cursor or (cursor and (first, last) != (0, cursor-1)):
            raise ValueError("organ retained history frontier mismatch")
        for child in spec["children"]:
            count, first, last = self.db.execute(
                "SELECT COUNT(*),MIN(seq),MAX(seq) FROM events WHERE session=?",
                (child["session"],)).fetchone()
            if count != cursor or (cursor and (first, last) != (0, cursor-1)):
                raise ValueError("organ child retained history frontier mismatch")
        state = dict(cursor=0, log_weights=np.log(prior.astype(np.float64)).tolist(),
                     child_commits=[self._frontier_commit(c["session"], 0) for c in spec["children"]],
                     cumulative_log_evidence=0.,
                     previous=sha(canonical(["genesis", sha(canonical(spec))])))
        for sequence in range(cursor):
            result, children = self._receipt(organ, sequence, spec, include_children=True)
            if (result["previous"] != state["previous"]
                    or [child["previous"] for child in children] != state["child_commits"]):
                raise ValueError("organ/child retained receipt chain mismatch")
            proposal = np.array(state["log_weights"])+np.log([child["evidence"] for child in children])
            normalizer = log_total(proposal)
            next_log_weights = proposal-normalizer
            weights = np.exp(next_log_weights)
            values = sum(w*np.array(child["values"]) for w, child in zip(weights, children))
            updated = dict(cursor=sequence+1, log_weights=next_log_weights.tolist(),
                           child_commits=[child["commit"] for child in children],
                           cumulative_log_evidence=state["cumulative_log_evidence"]+normalizer)
            expected = dict(state_sha=self._state_digest(updated), values=values.tolist(),
                            model_weights=weights.tolist(), evidence=float(np.exp(normalizer)),
                            cumulative_log_evidence=updated["cumulative_log_evidence"])
            if any(canonical(result[key]) != canonical(value) for key, value in expected.items()):
                raise ValueError("organ receipt fixed-mixture recurrence mismatch")
            updated["previous"] = result["commit"]
            state = updated
        return state

    def _organ(self, organ):
        row = self.db.execute("SELECT specification,specification_sha,state,state_sha "
                              "FROM belief_organs WHERE id=?", (organ,)).fetchone()
        if row is None or sha(row[0]) != row[1] or sha(row[2]) != row[3]:
            raise ValueError("organ absent or bytes changed")
        spec, state = json.loads(row[0]), json.loads(row[2])
        if (type(spec) is not dict or set(spec) != {
                "schema", "organ", "runtime", "owner_runtime", "children", "prior_f32_hex",
                "latent_order", "mechanism"} or type(state) is not dict or set(state) != {
                "cursor", "log_weights", "child_commits", "cumulative_log_evidence", "previous"}
                or canonical(spec) != row[0] or canonical(state) != row[2]
                or (spec["schema"], spec["organ"], spec["runtime"], spec["owner_runtime"])
                != (SCHEMA, organ, RUNTIME, OWNER_RUNTIME_ID)
                or spec["latent_order"] != ["plus", "minus"]
                or spec["mechanism"] != "fixed latent model choice"
                or type(spec["children"]) is not list or not 2 <= len(spec["children"]) <= 8):
            raise ValueError("organ runtime/specification identity mismatch")
        if any(type(child) is not dict or set(child) != {
                "cell", "session", "role", "model", "runtime", "epoch"}
                for child in spec["children"]):
            raise ValueError("organ child specification identity mismatch")
        for field in ("cell", "session", "role"):
            values = [child[field] for child in spec["children"]]
            if any(type(value) is not str or not value for value in values) or len(set(values)) != len(values):
                raise ValueError("distinct organ child identities required")
        for slot, child in enumerate(spec["children"]):
            if (child["cell"] != organ+"/cell/"+str(slot)
                    or child["session"] != organ+"/lease/"+str(slot)
                    or len(child["role"]) > 64 or type(child["epoch"]) is not int or child["epoch"] != 0
                    or any(type(child[field]) is not str or len(child[field]) != 64
                           or any(c not in "0123456789abcdef" for c in child[field])
                           for field in ("model", "runtime"))):
                raise ValueError("organ pinned genesis member identity mismatch")
        weights = np.array(state["log_weights"], dtype=np.float64)
        cursor = state["cursor"]
        if (type(cursor) is not int or not 0 <= cursor < 2**63
                or weights.shape != (len(spec["children"]),) or not np.isfinite(weights).all()
                or abs(log_total(weights)) > 1e-12
                or type(state["cumulative_log_evidence"]) not in (float, int)
                or not np.isfinite(state["cumulative_log_evidence"])
                or state["cumulative_log_evidence"] > 1e-12):
            raise ValueError("invalid organ probability state")
        prior = np.frombuffer(bytes.fromhex(spec["prior_f32_hex"]), dtype="<f4")
        if (prior.shape != weights.shape or not np.isfinite(prior).all() or np.any(prior <= 0)
                or abs(prior.astype(np.float64).sum()-1) > 1e-12):
            raise ValueError("organ fixed F32 prior identity mismatch")
        children = []
        for child in spec["children"]:
            current, model, child_state = self._session(child["session"])
            if ((current[0], current[1], model.identity, model.runtime_id, child_state.cursor)
                    != (child["cell"], child["epoch"], child["model"], child["runtime"], cursor)):
                raise ValueError("organ child frontier changed outside transaction")
            children.append((current, model, child_state))
        if state["child_commits"] != [self._frontier_commit(c["session"], cursor)
                                       for c in spec["children"]]:
            raise ValueError("organ child commitment mismatch")
        if canonical(self._audit_history(spec, cursor, prior)) != row[2]:
            raise ValueError("organ state/retained history recurrence mismatch")
        return spec, state, children

    def snapshot_organ(self, organ):
        with self.transaction():
            spec, state, children = self._organ(organ)
            weights = np.exp(state["log_weights"])
            values = sum(w*m.outputs(s) for w, (_, m, s) in zip(weights, children))
            return dict(specification=spec, state=state, values=values.tolist())

    def forecast_organ(self, organ):
        with self.transaction():
            _, state, children = self._organ(organ)
            return float(sum(w*m.forecast_plus(s) for w, (_, m, s)
                             in zip(np.exp(state["log_weights"]), children)))

    def observe(self, organ, sequence, observation):
        if (type(sequence) is not int or sequence < 0
                or type(observation) is not int or observation not in (-1, 1)):
            raise ValueError("valid sequence and scalar integer observation required")
        with self.transaction():
            spec, state, children = self._organ(organ)
            if sequence < state["cursor"]:
                old = self._receipt(organ, sequence, spec)
                if old["observation"] != observation:
                    raise ValueError("same organ event with different observation")
                return old
            if sequence != state["cursor"]:
                raise ValueError("out-of-order organ observation")
            child_results = []
            for child, (row, model, child_state) in zip(spec["children"], children):
                result, _ = self._apply(child["session"], sequence, observation, row, model, child_state)
                child_results.append(result)
            evidence = np.array([r["evidence"] for r in child_results], dtype=np.float64)
            if not np.isfinite(evidence).all() or np.any(evidence <= 0) or np.any(evidence > 1+1e-12):
                raise ValueError("invalid child predictive probability")
            proposal = np.array(state["log_weights"])+np.log(evidence)
            normalizer = log_total(proposal)
            next_log_weights = proposal-normalizer
            values = sum(w*np.array(r["values"]) for w, r in zip(np.exp(next_log_weights), child_results))
            updated = dict(cursor=sequence+1, log_weights=next_log_weights.tolist(),
                           child_commits=[r["commit"] for r in child_results],
                           cumulative_log_evidence=state["cumulative_log_evidence"]+normalizer)
            result = dict(schema=SCHEMA, organ=organ, sequence=sequence, observation=observation,
                          input_sha=sha(canonical(observation)), runtime=RUNTIME,
                          specification_sha=sha(canonical(spec)), state_sha=self._state_digest(updated),
                          child_commits=updated["child_commits"], previous=state["previous"],
                          values=values.tolist(), model_weights=np.exp(next_log_weights).tolist(),
                          evidence=float(np.exp(normalizer)),
                          cumulative_log_evidence=updated["cumulative_log_evidence"])
            result["commit"] = sha(canonical(result))
            updated["previous"] = result["commit"]
            raw_result, raw_state = canonical(result), canonical(updated)
            self.db.execute("INSERT INTO belief_organ_events VALUES(?,?,?,?,?)",
                            (organ, sequence, observation, raw_result, sha(raw_result)))
            self.db.execute("UPDATE belief_organs SET state=?,state_sha=? WHERE id=?",
                            (raw_state, sha(raw_state), organ))
            return result
