"""Fresh four-mode CPU forward and one existing final-projection VJP.

This is a new fixed-tower numerical profile. It never differentiates a hard
codec, tokenizer, F32 rounding map, saved old embedding, or native worker.
It is a library entry: the caller must supply an admitted absolute process
deadline, one CPU, memory/output limits, and actual normal/receipt binding.
"""
from hashlib import sha256
import importlib.metadata
from pathlib import Path
import struct
import sys

from ep_bootstrap import checked_file, make_store, parse, source_after
from ep_boundary import (PARAMETER, PROFILE, REVISION, canonical, decode_seed, digest,
                         identity, need, seal_ticket, validate_ticket)
from ep_recording import Calls, ImmediateStore


class LiveProjection:
    """One new packet; four forward tapes stay live until one joint pullback."""

    def __init__(self, package_root, source_manifest_sha256, model_root,
                 evidence_root, *, deadline_check):
        need(callable(deadline_check), "Enclosing absolute deadline callback")
        self.check = deadline_check
        self.handles = []
        self.closed = False
        self.forward_attempted = self.backward_attempted = False
        self.forward_complete = self.backward_complete = False
        self.failed = False
        self.units = []
        self.ticket = None
        self.parameter = None
        self.session = None
        self.report = None
        self.restore_flags = []
        self.check()
        root, modules, source, self.base_store = make_store(
            package_root, source_manifest_sha256, evidence_root)
        self.root, self.modules, self.source = root, modules, source
        self.store = ImmediateStore(self.base_store)
        self.store.capture("projection_new_profile_admission", {
            "profile": PROFILE, "source_manifest": source,
            "selected_existing_parameter": PARAMETER,
            "target_accesses": 0, "optimizer_steps": 0,
            "foundation_backbone_trainable": False,
            "original_CPU28_success_reused_as_new_success": False,
            "outer_normal_independently_admitted_here": False})
        try:
            self._open(model_root)
        except BaseException as error:
            self.failed = True
            self._failure("open", error)
            try:
                self._release()
                self.base_store.close()
                self.closed = True
            except BaseException as secondary:
                if hasattr(error, "add_note"):
                    error.add_note("Initialization prefix close also failed: " + repr(secondary))
            raise

    def _failure(self, stage, error):
        if self.closed:
            if hasattr(error, 'add_note'):
                error.add_note('The completed journal is closed; the outer controller must retain this terminal failure.')
            return
        try:
            self.store.capture("projection_failure_" + stage,
                {"stage": stage, "type": type(error).__name__, "message": str(error),
                 "forward_complete": self.forward_complete,
                 "backward_complete": self.backward_complete})
        except BaseException as secondary:
            # Never replace the original error with a failed prefix write.
            if hasattr(error, "add_note"):
                error.add_note("Failure retention also failed: " + repr(secondary))

    def _open(self, model_root):
        dependency = self.root / "dependencies" / "encoder"
        requirement = parse(checked_file(dependency / "ENVIRONMENT_REQUIREMENT.json"))
        from ep_environment import preparation_record
        self.observed_preparation = preparation_record(self.root, self.check)
        self.store.capture("projection_actual_python_binary", self.observed_preparation)
        tfroot = Path(importlib.metadata.distribution("transformers").locate_file("transformers"))
        source_originals = {}
        for name, pin in requirement["transformers_sources"].items():
            self.check()
            source_originals[name] = checked_file(tfroot / name, pin, cap=262144)
        self.store.capture("projection_actual_eleven_transformer_sources", source_originals)
        self.extra_sources = source_originals
        admission = self.modules["fresh_model_admission"]
        self.session = admission.load(model_root,
            checked_file(dependency / "MODEL_API.original.json", cap=2 << 20),
            checked_file(dependency / "RUNTIME_LOCK.original.json", cap=2 << 20),
            store=self.store, check=self.check)
        s = self.session
        torch, np, model = s["torch"], s["np"], s["model"]
        need(sys.byteorder == "little" and not torch.is_inference_mode_enabled(),
             "Fresh non-inference execution context required")
        self.calls = Calls(self.store, self.check, self.modules["fresh_tensor_words"], torch, np)
        need(type(model).__module__ == "transformers.models.embedding_gemma2.modeling_embedding_gemma2"
             and type(model).__name__ == "EmbeddingGemma2Model",
             "Actual fixed model implementation")
        named = dict(model.named_parameters())
        need(PARAMETER in named, "Existing shared final projection parameter")
        self.parameter = named[PARAMETER]
        layer = model.language_model.embedding_projection
        need(type(layer) is torch.nn.Linear and layer.weight is self.parameter
             and layer.bias is None and layer.out_features == 768
             and type(layer.in_features) is int and 1 <= layer.in_features <= 2048
             and tuple(self.parameter.shape) == (768, layer.in_features)
             and self.parameter.is_contiguous()
             and tuple(self.parameter.stride()) == (layer.in_features, 1),
             "Actual original final bias-free projection shape")
        self.restore_flags = [(p, p.requires_grad) for p in named.values()]
        for name, parameter in named.items():
            parameter.requires_grad_(name == PARAMETER)
        self.versions = {name: int(p._version) for name, p in named.items()}
        need(all(p.grad is None for p in named.values()), "Fresh no-optimizer parameter state")
        self.parameter_before = self._parameter_bytes()
        self.calls.keep("projection_parameter_before", {
            "name": PARAMETER, "weight": self.parameter,
            "shape": tuple(self.parameter.shape), "words": identity(self.parameter_before),
            "all_other_parameters_frozen": True, "parameter_versions": self.versions})
        self.towers = {"vision": 0, "audio": 0, "language": 0}
        self.projection_inputs = []
        for name, module in (("vision", model.vision_tower), ("audio", model.audio_tower),
                             ("language", model.language_model)):
            def counter(_module, _args, name=name):
                self.towers[name] += 1
            self.handles.append(module.register_forward_pre_hook(counter))
        def projection_hook(_module, args):
            # Hold the actual tensor until the complete model return has been saved.
            self.projection_inputs.append(tuple(args))
        self.handles.append(layer.register_forward_pre_hook(projection_hook))

    def _parameter_bytes(self):
        torch = self.session["torch"]
        p = self.parameter.detach().cpu().contiguous()
        return p.reshape(-1).view(torch.uint8).numpy().tobytes(order="C")

    def _unchanged(self):
        model = self.session["model"]
        need(self._parameter_bytes() == self.parameter_before,
             "No projection weight update while a live tape is outstanding")
        need({name: int(p._version) for name, p in model.named_parameters()} == self.versions,
             "No in-place parameter mutation during this session")
        need(all(p.grad is None for p in model.parameters()),
             "autograd.grad does not accumulate optimizer gradients")

    def forward(self, packet_identity, observed_payloads):
        need(not self.closed and not self.failed and not self.forward_attempted,
             "Exactly one attempted four-mode forward")
        self.forward_attempted = True
        try:
            return self._forward(packet_identity, observed_payloads)
        except BaseException as error:
            self.failed = True
            self._failure("forward", error)
            raise

    def _forward(self, packet_identity, observed_payloads):
        from ep_boundary import SHA
        need(type(packet_identity) is str and SHA.fullmatch(packet_identity),
             "Identity from original admitted observed packet")
        need(type(observed_payloads) is tuple and len(observed_payloads) == 4
             and all(type(x) is bytes and 0 < len(x) <= 1 << 20 for x in observed_payloads),
             "Four ordered bounded observed payloads; no target argument")
        s = self.session
        torch, np = s["torch"], s["np"]
        need(not torch.is_inference_mode_enabled(), "No caller inference context")
        pairs = []
        mode_records = []
        for mode, observed in enumerate(observed_payloads):
            self.check()
            self.store.gate()
            self._unchanged()
            before = dict(self.towers)
            args = self.modules["prior_encode_epic64"].processor_arguments(
                mode, observed, self.modules["neural_media_codecs"], np,
                s["Image"], s["VideoMetadata"])
            returned = self.calls.call("processor",
                {"mode": mode, "observed": observed, "arguments": args},
                lambda: s["processor"](**args, return_tensors="pt", padding=True,
                                       truncation=False))
            inputs = dict(returned)
            meta = inputs.pop("video_metadata", None)
            required = (set(), {"pixel_values", "image_position_ids"},
                        {"input_features", "input_features_mask"},
                        {"pixel_values_videos", "video_position_ids", "num_frames_per_video"})[mode]
            need(required <= inputs.keys() and
                 len({"pixel_values", "pixel_values_videos", "input_features"} & inputs.keys()) == int(mode != 0)
                 and "input_ids" in inputs and "attention_mask" in inputs,
                 "Original actual modality processor branch")
            need(all(torch.is_tensor(t) for t in inputs.values())
                 and inputs["input_ids"].ndim == 2 and inputs["input_ids"].shape[0] == 1
                 and 1 <= inputs["input_ids"].shape[1] <= 1024
                 and sum(t.numel() * t.element_size() for t in inputs.values()) <= 16 << 20
                 and all(t.device.type == "cpu" and bool(torch.isfinite(t).all()) for t in inputs.values()),
                 "Complete bounded finite processor tensors")
            need(mode != 3 or (meta is not None and inputs["num_frames_per_video"].tolist() == [4]),
                 "Exactly four observed video frames")
            self.projection_inputs = []
            def invoke():
                with torch.enable_grad():
                    return s["model"](**inputs)
            try:
                output = self.calls.call("model_forward", {
                    "mode": mode, "input_sha256": sha256(observed).hexdigest(),
                    "inputs": inputs, "model_revision": REVISION,
                    "trainable_parameter": PARAMETER}, invoke)
            except BaseException as error:
                try:
                    self.calls.keep("partial_projection_inputs", tuple(self.projection_inputs))
                except BaseException as secondary:
                    if hasattr(error, "add_note"):
                        error.add_note("Projection prefix retention failed: " + repr(secondary))
                raise
            hooks = self.calls.keep("complete_projection_inputs", tuple(self.projection_inputs))
            need(len(self.projection_inputs) == 1 and len(self.projection_inputs[0]) == 1,
                 "Exactly one actual final projection invocation")
            pre = self.projection_inputs[0][0]
            hidden = output.last_hidden_state
            tokens = inputs["input_ids"].shape[1]
            need(torch.is_tensor(pre) and tuple(pre.shape) == (1, tokens, self.parameter.shape[1])
                 and pre.dtype == torch.float32 and not pre.requires_grad
                 and pre.is_contiguous()
                 and tuple(pre.stride()) == (tokens * self.parameter.shape[1], self.parameter.shape[1], 1)
                 and pre.numel() * pre.element_size() <= 8 << 20
                 and bool(torch.isfinite(pre).all()), "Fixed tower preprojection tensor")
            need(tuple(hidden.shape) == (1, tokens, 768) and hidden.dtype == torch.float32
                 and hidden.requires_grad and bool(torch.isfinite(hidden).all()),
                 "Live complete F32 final projection output")
            def pool():
                with torch.enable_grad():
                    mask = inputs["attention_mask"].unsqueeze(-1).float()
                    count = mask.sum(1)
                    pooled = (hidden.float() * mask).sum(1) / count
                    norm = torch.linalg.vector_norm(pooled, ord=2, dim=-1, keepdim=True)
                    unit = torch.nn.functional.normalize(pooled, p=2, dim=-1, eps=1e-12)
                    return {"mask": mask, "count": count, "pooled": pooled,
                            "norm": norm, "unit": unit}
            pooled = self.calls.call("pooling", {"mode": mode, "model_call_id": self.calls.number,
                                               "input_sha256": sha256(observed).hexdigest()}, pool)
            need(tuple(pooled["unit"].shape) == (1, 768)
                 and bool((pooled["count"] > 0).all())
                 and bool((pooled["norm"] > 1e-12).all())
                 and all(bool(torch.isfinite(pooled[k]).all()) for k in ("pooled", "unit", "norm"))
                 and pooled["unit"].requires_grad,
                 "Non-clamped nonzero finite unit normalization")
            vector = np.stack([pooled["pooled"][0].detach().numpy(),
                               pooled["unit"][0].detach().numpy()]).astype("<f4")
            raw = vector.tobytes(order="C")
            returned_ref = self.calls.keep("raw_unit_f32", {
                "mode": mode, "input_sha256": sha256(observed).hexdigest(),
                "raw_and_unit_f32le": raw, "projection_inputs": hooks,
                "towers_before": before, "towers_after": dict(self.towers)})
            need(len(raw) == 6144 and np.isfinite(vector).all()
                 and abs(float(np.linalg.norm(vector[1].astype(np.float64))) - 1.0) <= 1e-5,
                 "Original finite unit-F32 value boundary")
            delta = {name: self.towers[name] - before[name] for name in before}
            need(delta == {"vision": int(mode in (1, 3)), "audio": int(mode == 2), "language": 1},
                 "Actual four-mode tower call count")
            self.units.append(pooled["unit"])
            pairs.append(raw.hex())
            mode_records.append({"mode": mode, "pair": identity(raw), "return": returned_ref})
            self.projection_inputs = []
        unit_words = []
        for raw in pairs:
            unit_words.extend(struct.unpack("<1536f", bytes.fromhex(raw))[768:])
        session_id = digest({"source": self.source, "evidence_root": str(self.base_store.root.resolve()),
                             "parameter": identity(self.parameter_before)})
        ticket = seal_ticket({
            "schema": "ndu.encoder-live-value-ticket.v1", "profile": PROFILE,
            "model_revision": REVISION, "source_manifest_sha256": self.source["sha256"],
            "packet_identity": packet_identity,
            "input_sha256": [sha256(x).hexdigest() for x in observed_payloads],
            "raw_unit_pairs_f32le_hex": pairs,
            "embedding_f64le_hex": struct.pack("<3072d", *unit_words).hex(),
            "projection_parameter": PARAMETER,
            "projection_words": identity(self.parameter_before), "live_session_id": session_id})
        validate_ticket(ticket)
        self.calls.keep("four_mode_live_value_ticket", {"ticket": ticket, "modes": mode_records})
        self._unchanged()
        self.ticket = parse(canonical(ticket))
        self.forward_complete = True
        # This JSON value can be passed to the separately admitted F64 NDU process.
        # Returning it does not serialize or transfer the Torch autograd graph.
        return ticket

    def pullback(self, cotangent_ticket):
        need(not self.closed and not self.failed and self.forward_complete
             and not self.backward_attempted, "One pullback at the same live fresh point")
        self.backward_attempted = True
        try:
            return self._pullback(cotangent_ticket)
        except BaseException as error:
            self.failed = True
            self._failure("pullback", error)
            raise

    def _pullback(self, cotangent_ticket):
        s = self.session
        torch, np = s["torch"], s["np"]
        self._unchanged()
        cotangent_ticket = parse(canonical(cotangent_ticket))
        seed64_raw = decode_seed(self.ticket, cotangent_ticket)
        seed64 = np.frombuffer(seed64_raw, dtype="<f8").reshape(4, 1, 768).copy()
        seed64_ref = self.calls.keep("actual_ndu_f64_seed", {
            "cotangent_ticket": cotangent_ticket, "all_f64_words": seed64_raw})
        # Explicit numerical adapter; this is not the derivative of F32 rounding.
        seed32 = torch.from_numpy(seed64).to(dtype=torch.float32)
        seed32_ref = self.calls.keep("actual_cast_f32_seed", {
            "cast": "torch CPU float64 to float32", "seed64_reference": seed64_ref,
            "seed32": seed32, "exact_real_or_IEEE_cast_derivative_claimed": False})
        need(bool(torch.isfinite(seed32).all()), "F32 seed cast overflow is refused")
        need(not torch.is_inference_mode_enabled(), "No inference context at pullback")
        self.check()
        def invoke():
            with torch.enable_grad():
                return torch.autograd.grad(tuple(self.units), (self.parameter,),
                    grad_outputs=tuple(seed32[i] for i in range(4)),
                    retain_graph=False, create_graph=False, allow_unused=False)
        gradient = self.calls.call("projection_vjp", {
            "value_ticket_sha256": self.ticket["ticket_sha256"],
            "cotangent_ticket_sha256": cotangent_ticket["cotangent_ticket_sha256"],
            "parameter_before": identity(self.parameter_before),
            "seed64": seed64_ref, "seed32": seed32_ref,
            "four_forward_tapes_consumed_once": True}, invoke)
        need(type(gradient) is tuple and len(gradient) == 1
             and tuple(gradient[0].shape) == tuple(self.parameter.shape)
             and gradient[0].dtype == torch.float32 and gradient[0].device.type == "cpu"
             and bool(torch.isfinite(gradient[0]).all()), "Complete finite actual parameter VJP")
        self._unchanged()
        g = gradient[0].detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes(order="C")
        result = {"schema": "ndu.encoder-projection-vjp-return.v1",
            "profile": PROFILE, "parameter": PARAMETER, "shape": list(self.parameter.shape),
            "gradient_f32le": g, "gradient_words": identity(g),
            "value_ticket_sha256": self.ticket["ticket_sha256"],
            "cotangent_ticket_sha256": cotangent_ticket["cotangent_ticket_sha256"],
            "parameter_words": identity(self.parameter_before),
            "numerical_semantics": "Torch CPU F32 autograd of the admitted live operations with explicit F32 cotangent cast",
            "foundation_backbone_parameter_gradients": None,
            "hard_codec_or_raw_media_gradient": None, "optimizer_step_performed": False,
            "IEEE_whole_program_derivative_claimed": False}
        ref = self.calls.keep("projection_pullback_complete", result)
        self.units = []
        self.backward_complete = True
        return result, ref

    def finish(self):
        return self._finish('live')

    def seal_forward(self):
        """Close a fresh forward for a later explicitly counted projection replay."""
        return self._finish('forward')

    def _finish(self, stage):
        need(stage in ('live', 'forward') and not self.closed and not self.failed
             and self.forward_complete, 'Complete fresh forward required before close')
        if stage == 'live':
            need(self.backward_complete, 'Live close requires the one complete shared VJP')
        else:
            need(not self.backward_attempted, 'Forward-only close precedes any attempted reverse')
        try:
            self._unchanged()
            s = self.session
            assets = self.modules["fresh_model_admission"].asset_identity(
                s["model_root"], s["api"], self.check)
            transformer_after = {}
            for name, before in self.extra_sources.items():
                self.check()
                after = checked_file(s["transformer_root"] / name, cap=262144)
                need(after == before, "All eleven admitted model sources unchanged")
                transformer_after[name] = identity(after)
            from ep_environment import preparation_record
            portable_after = preparation_record(self.root, self.check)
            need(portable_after == self.observed_preparation,
                 "Actual portable binary, packages and preparation originals unchanged")
            package_after = source_after(self.root, self.source["sha256"])
            rows = self.calls.rows
            counts = {role: sum(row["role"] == role for row in rows) for role in Calls.CAPS}
            self.calls.keep("projection_complete_finish" if stage == 'live' else 'projection_forward_finish', {
                "assets_after": assets, "sources_after": transformer_after,
                "package_after": package_after, "portable_preparation_after": portable_after,
                "parameter_after": self.parameter, "calls": self.calls.report(),
                "towers": dict(self.towers), "optimizer_steps": 0})
            need(assets == s["assets"] and counts == {
                "processor": 4, "model_forward": 4, "pooling": 4,
                "projection_vjp": int(stage == 'live')}
                and all(row["attempted"] and row["returned"] and row["durable"] for row in rows)
                and self.towers == {"vision": 2, "audio": 1, "language": 4},
                "Actual complete new profile count and asset closure")
            self.report = {"schema": "ndu.encoder-projection-session.v1", "passed": False,
                "profile": PROFILE, "stage": stage, "calls": self.calls.report(), "towers": dict(self.towers),
                "model_loads": 1, "foundation_forwards": 4, "shared_projection_vjps": int(stage == 'live'),
                "optimizer_steps": 0, "target_reads": 0,
                "transformer_sources_after": transformer_after, "package_after": package_after}
            self._release()
            checkpoint = self.base_store.readback_checkpoint()
            closed = self.base_store.close()
            self.closed = True
            need(checkpoint["status"] == closed["status"] == "ACKNOWLEDGED_COMPLETE",
                 "Complete acknowledged frame readback and close are required")
            from ep_readback import complete_readback
            typed, unused_tape = complete_readback(self.base_store.root, self.report,
                                                  check=self.check, stage=stage)
            need(source_after(self.root, self.source['sha256']) == package_after,
                 'Complete source identity unchanged through typed readback')
            self.report['passed'] = True
            return {"report": self.report, "readback_checkpoint": checkpoint,
                    "close": closed, "complete_typed_readback": typed}
        except BaseException as error:
            self.failed = True
            if self.report is not None:
                self.report['passed'] = False
            self._failure("finish", error)
            raise

    def _release(self):
        for handle in self.handles:
            handle.remove()
        self.handles = []
        self.units = []
        self.projection_inputs = []
        for parameter, original in self.restore_flags:
            parameter.requires_grad_(original)
        self.restore_flags = []
        self.parameter = None
        if self.session is not None:
            self.session["model"] = None

    def close_failed(self):
        """Best-effort retained prefix; caller's original absolute close timer remains active."""
        need(not self.closed, "No repeated close")
        self.closed = True
        self.failed = True
        self._release()
        return self.base_store.close()

