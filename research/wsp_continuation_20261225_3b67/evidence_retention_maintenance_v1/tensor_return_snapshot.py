"""CPU tensor byte adapter. Torch is supplied by the already admitted caller."""


def describe(torch, value):
    if not isinstance(value, torch.Tensor):
        return {"type": type(value).__module__ + "." + type(value).__qualname__,
                "byte_length": None, "supported_tensor": False}
    return {"type": type(value).__module__ + "." + type(value).__qualname__,
            "dtype": str(value.dtype), "device": str(value.device),
            "layout": str(value.layout), "shape": list(value.shape),
            "byte_length": value.numel() * value.element_size(),
            "supported_tensor": True}


def encode(torch, value):
    if not isinstance(value, torch.Tensor) or value.device.type != "cpu" or value.layout != torch.strided:
        raise ValueError("Only a returned dense CPU tensor can be exported by this adapter")
    # No conversion to float, no finite-value check and no model invocation.
    return value.detach().contiguous().reshape(-1).view(torch.uint8).numpy().tobytes()
