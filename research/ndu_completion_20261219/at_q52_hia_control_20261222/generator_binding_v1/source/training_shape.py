"""Training-only model layout precondition; this does not revise the public v1 sampler API."""
import torch
from model import GENERATOR_SHAPES, JointLowCost, key


def fixed_training_model(model):
    if type(model) is not JointLowCost or type(model.theta) is not torch.nn.ParameterDict:
        raise ValueError("training_exact_model_and_parameter_dictionary_types")
    modules = dict(model.named_modules())
    if set(modules) != {"", "theta"} or modules[""] is not model or modules["theta"] is not model.theta:
        raise ValueError("training_exact_module_tree")
    shapes = {"theta." + key(name): shape for name, shape in GENERATOR_SHAPES.items()}
    shapes.update(alpha=(96, 3), beta=(3,))
    parameters = dict(model.named_parameters())
    if set(parameters) != set(shapes) or set(model.theta) != {key(n) for n in GENERATOR_SHAPES}:
        raise ValueError("training_complete_named_parameter_set")
    for name, parameter in parameters.items():
        if type(parameter) is not torch.nn.Parameter or tuple(parameter.shape) != shapes[name] or parameter.device.type != "cpu" or parameter.dtype != torch.float64 or parameter.requires_grad is not True:
            raise ValueError("training_parameter_layout:" + name)
    expected_buffers = {"mean": (96,), "scale": (96,), "costs": (320,)}
    buffers = dict(model.named_buffers())
    if set(buffers) != set(expected_buffers):
        raise ValueError("training_complete_buffer_set")
    for name, value in buffers.items():
        if type(value) is not torch.Tensor or tuple(value.shape) != expected_buffers[name] or value.device.type != "cpu" or value.dtype != torch.float64 or value.requires_grad:
            raise ValueError("training_buffer_layout:" + name)
    return {"parameters": len(parameters), "buffers": len(buffers), "modules": len(modules)}
