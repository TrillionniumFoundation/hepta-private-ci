"""Actual hooks for the new initial-state qualification; no implicit work estimates."""
import torch

EXPECTED_COUNTS = dict(
    full_forward_entries=71, full_forward_completed=54,
    stem_entries=54, decoder_entries=54, input_projection_entries=106, head_entries=52,
    completed_block_events=20160, completed_dense_macs=192657408,
    completed_output_tensor_bytes=4322304,
)


class InitialMeter:
    def __init__(self, evidence):
        self.evidence = evidence
        self.counts = {key: 0 for key in EXPECTED_COUNTS}
        self.rows = []
        self.handles = []
        self.capture = {}

    def add(self, kind, event, **values):
        if len(self.rows) >= 4096:
            raise RuntimeError("bounded initial-state hook records")
        self.rows.append(dict(index=len(self.rows), stage=self.evidence.stage,
                              kind=kind, event=event, **values))

    def start_capture(self):
        self.capture = {"projection_inputs": [], "projection_outputs": [],
                        "generation": None, "state_argument": None, "decoder_input": None}

    def attach(self, kind, model, conditioners, adapters):
        if self.handles:
            raise RuntimeError("detach previous modality hooks first")
        def model_enter(module, args):
            self.counts["full_forward_entries"] += 1
            value = args[0]
            self.add(kind, "full_forward_enter", shape=list(value.shape)
                     if isinstance(value, torch.Tensor) else None)
            self.evidence.check()
        def model_done(module, args, output):
            self.counts["full_forward_completed"] += 1
            tensor = output["reconstruction"]
            count = tensor.numel() * tensor.element_size()
            self.counts["completed_output_tensor_bytes"] += count
            self.add(kind, "full_forward_complete", output_bytes=count)
        def stem_enter(module, args, kwargs):
            self.counts["stem_entries"] += 1
            self.capture["generation"] = args[0]
            self.capture["state_argument"] = kwargs.get("state")
            self.add(kind, "stem_enter", shape=list(args[0].shape))
        def decoder_enter(module, args):
            self.counts["decoder_entries"] += 1
            self.capture["decoder_input"] = args[0]
            self.add(kind, "decoder_enter", shape=list(args[0].shape))
        def projection_enter(module, args):
            self.counts["input_projection_entries"] += 1
            self.capture.setdefault("projection_inputs", []).append(args[0])
            self.add(kind, "input_projection_enter", shape=list(args[0].shape))
        def projection_done(module, args, output):
            self.capture.setdefault("projection_outputs", []).append(output)
        def head_enter(role):
            def hook(module, args):
                self.counts["head_entries"] += 1
                self.add(kind, "head_enter", role=role, shape=list(args[0].shape))
            return hook
        def block_done(module, args, output):
            count = args[0].shape[0] * args[0].shape[1]
            self.counts["completed_block_events"] += count
            self.add(kind, "block_complete", events=count)
        def linear_done(name):
            def hook(module, args, output):
                count = args[0].numel() * module.out_features
                self.counts["completed_dense_macs"] += count
                self.add(kind, "linear_complete", site=name, macs=count)
            return hook
        for root in [model, *adapters]:
            self.handles += [root.register_forward_pre_hook(model_enter),
                             root.register_forward_hook(model_done)]
        self.handles += [
            model.stem.register_forward_pre_hook(stem_enter, with_kwargs=True),
            model.decoder.register_forward_pre_hook(decoder_enter),
            model.stem.input_projection.register_forward_pre_hook(projection_enter),
            model.stem.input_projection.register_forward_hook(projection_done),
        ]
        self.handles += [block.register_forward_hook(block_done) for block in model.stem.blocks]
        self.handles += [module.register_forward_hook(linear_done("model."+name))
                         for name,module in model.named_modules() if isinstance(module,torch.nn.Linear)]
        for role,conditioner in conditioners.items():
            self.handles += [conditioner.head.register_forward_pre_hook(head_enter(role)),
                             conditioner.head.register_forward_hook(linear_done("conditioner."+role+".head"))]

    def totals(self):
        return dict(self.counts)

    def snapshot(self):
        return dict(counts=self.totals(), rows=list(self.rows),
            validation_only_wrapper_entries_are_counted=True,
            full_forward_entries_include_expected_17_rejected_adapter_calls=True,
            failed_partial_work_not_assumed_zero=True,
            excluded_work=["nonlinearities","backward","scalar arithmetic","I/O","unknown work inside failed kernels"])

    def detach(self):
        for handle in self.handles:
            handle.remove()
        self.handles = []
        self.capture = {}
