"""Independent actual forward hooks, including source-direct references."""
from torch import nn


class ForwardMeter:
    def __init__(self, models):
        self.rows = {kind:{axis:0 for axis in ("dense_macs", "neural_calls", "events")} for kind in models}
        self.handles = []
        for kind,model in models.items():
            def linear(module, args, output, kind=kind):
                self.rows[kind]["dense_macs"] += output.numel()*module.in_features
            def root(module, args, kind=kind):
                self.rows[kind]["neural_calls"] += 1
            def events(module, args, kind=kind):
                self.rows[kind]["events"] += int(args[0].shape[0])*int(args[0].shape[1])
            for module in model.modules():
                if isinstance(module, nn.Linear):
                    self.handles.append(module.register_forward_hook(linear))
            roots = (model,) if kind == "text" else (model.stem, model.head if kind == "video" else model.decoder)
            for module in roots:
                self.handles.append(module.register_forward_pre_hook(root))
            sequence = model if kind == "text" else model.stem
            self.handles.append(sequence.register_forward_pre_hook(events))

    def close(self):
        for handle in self.handles:
            handle.remove()
