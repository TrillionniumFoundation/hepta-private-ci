"""Four real original models, with one predeclared decoder-bias edit."""
from dataclasses import asdict
import io
from pathlib import Path
import sys

import torch
import text_models
import image_models
import speech_models
from durable_state_v1.budget_types import Binding, action_set_digest
from real_adapters import NeuralAdapter
from joint_state_v1.joint_owner import CONTROL_ACTIONS

from .common import canonical, digest, read_file, close_preserving
from .contract import (need, VERSION, MEMBERS, KINDS, CHECKPOINTS, INPUTS,
                       EDIT_NAME, EDIT_RULE, ELEMENTS, EDIT_CAP, resource_record)
from .private_inputs import PrivateInputs
from .model_words import (all_parameters, public_parameters, bias_words,
                          check_parameter_identity)
from .source_pins import PINS
from .lifecycle_guard import model_witness, require_unchanged


class Registry:
    def __init__(self, request, m):
        self.m, self.request = m, request
        self.private = PrivateInputs(request.private_inputs, m)
        self.models = {}
        self.types = self._types()
        for name, kind in zip(MEMBERS, KINDS):
            self.models[name] = m.step("model_load", 2000000,
                lambda kind=kind: self._load(kind))
        before = all_parameters(self.models, m)
        for kind in ("image", "speech"):
            need(public_parameters({kind: before[kind + "0"]})
                 == public_parameters({kind: before[kind + "1"]}),
                 "SAME_ORIGINAL_PARENT_PARAMETERS")
        self.edit = self._edit(before)
        self.parameters = all_parameters(self.models, m)
        self._check_edit(before, self.parameters)
        self.edit_raw = m.encode("edit_encode", "decoder-bias-edit", self.edit, EDIT_CAP)
        self.identity = m.step("binding", 65536, self._identity)
        self.objective = digest(canonical(self.identity["objective"]))
        self.generation = digest(canonical(self.identity["generation"]))
        self.profile = resource_record()
        self.resource_digest = digest(canonical(self.profile))
        self.bindings = self._bindings()
        self.guard_baseline = model_witness(self, "after_original_edit_and_hashes")

    def _types(self):
        repo = Path(self.request.repo)
        source = repo / "research/ndu_portfolio_continuation_20261229/natural_inputs"
        for module, rel in ((text_models, "text_models.py"),
                (image_models, "image_reconstruction/image_models.py"),
                (speech_models, "speech_reconstruction/speech_models.py")):
            need(Path(module.__file__).resolve() == (source / rel).resolve(),
                 "ACTUAL_MODEL_SOURCE_LOCATION")
        upstream = repo / "tools/hcsn/direct_stem_20261227/upstream"
        for name in ("config", "model"):
            size, sha = PINS["natural_text_frozen_hcsn." + name]
            read_file(upstream / (name + ".py"), size, self.m, "source", sha, size)
        need("natural_text_frozen_hcsn" not in sys.modules, "FRESH_HCSN_TYPE_LOAD")
        def load():
            config, language = text_models.hcsn_types(repo)
            stem = sys.modules[language.__module__].HCSNStem
            return config, stem
        return self.m.step("types", 65536, load)

    def _load(self, kind):
        context = torch.random.fork_rng(devices=[])
        context.__enter__()
        primary = None
        try:
            model = (image_models.HCSNImage(self.types) if kind == "image"
                     else speech_models.HCSNSpeech(self.types))
            conf = self.private.configs[kind]
            need(type(conf) is dict and conf.get("model") == model.configuration
                 and conf.get("checkpoint", {}).get("sha256") == CHECKPOINTS[kind],
                 "ORIGINAL_MODEL_CONFIGURATION")
            saved = torch.load(io.BytesIO(self.private.parents[kind]),
                               weights_only=True, map_location="cpu")
            need(isinstance(saved, dict) and len(saved) == 22, "PARENT_STATE_DICT")
            model.load_state_dict(saved, strict=True)
            model.eval().requires_grad_(False)
            return model
        except BaseException as error:
            primary = error
            self.m.fail(error)
            raise
        finally:
            close_preserving(lambda: context.__exit__(None, None, None), primary, self.m)

    def _edit(self, before):
        def perform():
            records = []
            with torch.no_grad():
                for kind in ("image", "speech"):
                    model = self.models[kind + "1"]
                    raw_before = bias_words(model, kind)
                    self.m.trace["edit_pending"] = dict(kind=kind,
                        before_hex=raw_before.hex(), after_hex=None)
                    dict(model.named_parameters())[EDIT_NAME].add_(1 / 16)
                    raw_after = bias_words(model, kind)
                    self.m.trace["edit_prefix"] = records
                    self.m.trace["edit_pending"] = dict(kind=kind,
                        before_hex=raw_before.hex(), after_hex=raw_after.hex())
                    need(raw_before != raw_after, "ACTUAL_EDIT_CHANGED_NO_WORD")
                    records.append(dict(kind=kind, member=kind + "1", parameter=EDIT_NAME,
                        elements=ELEMENTS[kind], before_hex=raw_before.hex(),
                        after_hex=raw_after.hex(), parent=CHECKPOINTS[kind]))
                    self.m.work.check()
            return dict(schema="hepta.real-is-bank-parameter-edit.v1", rule=EDIT_RULE,
                        arithmetic="actual CPU float32 addition; no real-difference claim",
                        records=records, training_calls=0, quality_selection=False)
        return self.m.step("edit", 65536, perform)

    def _check_edit(self, before, after):
        for name, kind in zip(MEMBERS, KINDS):
            a = before[name]
            b = after[name]
            need(a["addresses"] == b["addresses"], "EDIT_REPLACED_PARAMETER_STORAGE")
            left = {x["name"]: x for x in a["tensors"]}
            right = {x["name"]: x for x in b["tensors"]}
            if name.endswith("0"):
                need(a == b, "BASE_VERSION_CHANGED")
            else:
                need(a["tree_digest"] != b["tree_digest"]
                     and all(left[n] == right[n] for n in left if n != EDIT_NAME),
                     "UNDECLARED_PARAMETER_EDIT")
                need(left[EDIT_NAME]["shape"] == right[EDIT_NAME]["shape"],
                     "EDIT_CHANGED_PARAMETER_SHAPE")

    def _identity(self):
        params = public_parameters(self.parameters)
        targets = dict(input_digests=INPUTS, valid_count=self.private.valid_count,
                       manifest_sha256=self.private.manifest_sha,
                       selected_models={k: self.private.manifest["models"][k]
                                        for k in ("image", "speech")},
                       file_identities=self.private.file_records)
        generation = dict(schema=VERSION, source_generation=self.request.expected_source_generation,
            parents=CHECKPOINTS, parameters=params, edit_sha256=digest(self.edit_raw))
        objective = dict(schema=VERSION, purpose="OFFLINE_SAME_TARGET_OUTPUT_BANK",
            generation=generation, targets=targets, resource_profile=resource_record(),
            same_context_multimodal=False, future_h36_objective=None)
        return dict(generation=generation, objective=objective)

    def _bindings(self):
        def bind():
            result = {}
            for name, kind in zip(MEMBERS, KINDS):
                support = dict(member=name, kind=kind, component=int(name[-1]),
                    input_digest=INPUTS[kind], parameter=self.parameters[name]["tree_digest"],
                    manifest=self.private.manifest["models"][kind],
                    source_generation=self.request.expected_source_generation)
                result[name] = Binding(self.generation, self.objective,
                    action_set_digest(("initialize", "readout", "stop")),
                    digest(canonical(support)), self.resource_digest)
            result["controller"] = Binding(self.generation, self.objective,
                action_set_digest(CONTROL_ACTIONS),
                digest(canonical(dict(schema=VERSION, members=MEMBERS, bank_generation=self.generation))),
                self.resource_digest)
            return result
        return self.m.step("binding", 65536, bind)

    def check(self):
        self.private.check_values()
        value = check_parameter_identity(self.models, self.parameters, self.m)
        self.guard_baseline = model_witness(self, "after_full_forward_parameter_check")
        return value

    def check_no_forward(self, phase):
        require_unchanged(self, phase)

    def adapters(self):
        return {name: (NeuralAdapter(kind, self.models[name], self.bindings[name], INPUTS[kind]),
                       self.bindings[name]) for name, kind in zip(MEMBERS, KINDS)}
