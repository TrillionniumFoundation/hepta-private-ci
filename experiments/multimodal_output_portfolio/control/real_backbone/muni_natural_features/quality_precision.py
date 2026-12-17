"""Prospective strict precision admission; no model/tensor work or Torch import."""
SCHEMA = "muni-natural-precision-v1"


def expected(route):
    if route not in ("cpu_reference", "cuda_t4"):
        raise ValueError("explicit supported precision route required")
    cpu = route == "cpu_reference"
    return {"schema": SCHEMA, "route": route,
            "cpu_autocast": False, "cuda_autocast": False,
            "matmul_precision": "highest", "matmul_tf32": False,
            "cudnn_tf32": False, "mkldnn_precision_checked": cpu,
            "mkldnn_matmul_precision": "ieee" if cpu else None,
            "mkldnn_conv_precision": "ieee" if cpu else None}


def check(torch, route):
    required = expected(route)
    cpu = route == "cpu_reference"
    actual = {"schema": SCHEMA, "route": route,
              "cpu_autocast": torch.is_autocast_enabled("cpu"),
              "cuda_autocast": torch.is_autocast_enabled("cuda"),
              "matmul_precision": torch.get_float32_matmul_precision(),
              "matmul_tf32": bool(torch.backends.cuda.matmul.allow_tf32),
              "cudnn_tf32": bool(torch.backends.cudnn.allow_tf32),
              "mkldnn_precision_checked": cpu,
              "mkldnn_matmul_precision":
                  torch.backends.mkldnn.matmul.fp32_precision if cpu else None,
              "mkldnn_conv_precision":
                  torch.backends.mkldnn.conv.fp32_precision if cpu else None}
    if actual != required:
        raise RuntimeError("effective precision does not match the frozen route: " + repr(actual))
    return actual


def configure(torch, route):
    """Owned admission/science process only; mixed-API query errors fail closed."""
    expected(route)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    # v2.14.1 highest updates both CUDA and MKLDNN matmul; the CUDA bool alone does not.
    torch.set_float32_matmul_precision("highest")
    if route == "cpu_reference":
        # CLIP's patch embedding also uses CPU Conv2d, beyond the MUNI MLP.
        torch.backends.mkldnn.conv.fp32_precision = "ieee"
    return check(torch, route)
