"""Fresh Colab FP64 qualification and complete-cost timing of pinned polynomial candidate."""
import hashlib
import importlib.util
import json
import os
import pathlib
import platform
import statistics
import sys
import tempfile
import time
import traceback
from types import SimpleNamespace

REQUEST_ID = "hcsn-polynomial-tensor-sunfo-gpu-20261214-v1"
OUTPUT_NAME = "polynomial_gpu_result.json"
SOURCES = {"tools/hcsn/native_contact_20261213/tensor_kernel.py":{"sha256":"46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3","text":"\"\"\"Batched eager tensor realization of the bounded dual-contact reference.\n\nAll pricing arithmetic and autograd stay on the input device. Only CPU float64\nhas been qualified; CUDA uses the same tensor operations but needs its own run.\nThe strict data-dependent guards synchronize scalar status on CUDA. Both\nchannels are C1 across zero; a mathematical Hessian there is generally absent.\nNumerical evaluation still uses 16-point Gauss-Legendre quadrature.\n\"\"\"\nimport math\n\nimport torch\n\nLOWER = [.0795, .0198, .268, 6.36, 61.5, .228, .0345, .995]\nUPPER = [.0805, .0202, .272, 6.42, 61.86, .232, .0355, 1.005]\n_NODES = [.09501250983763744, .2816035507792589, .45801677765722737,\n          .6178762444026438, .755404408355003, .8656312023878318,\n          .9445750230732326, .9894009349916499]\n_WEIGHTS = [.1894506104550685, .1826034150449236, .16915651939500254,\n            .14959598881657673, .12462897125553403, .09515851168249279,\n            .06225352393864789, .027152459411754095]\n\n\ndef _require(condition, message):\n    if not bool(condition.all()):\n        raise ValueError(message)\n\n\ndef _tensor_contract(value):\n    if value.dtype != torch.float64 or value.device.type not in (\"cpu\", \"cuda\"):\n        raise ValueError(\"contact tensor inputs require float64 on CPU or CUDA\")\n\n\ndef _cdf(value):\n    return .5 * torch.special.erfc(-value / math.sqrt(2))\n\n\ndef _model(parameters):\n    _tensor_contract(parameters)\n    if parameters.ndim < 1 or parameters.shape[-1] != 8 or not parameters.numel():\n        raise ValueError(\"expected nonempty [..., 8] free physical parameters\")\n    _require(torch.isfinite(parameters) & (parameters >= parameters.new_tensor(LOWER))\n             & (parameters <= parameters.new_tensor(UPPER)), \"physical parameter outside dual-contact profile\")\n    r, delta, tax, coupon, principal, sigma, liquidity, maturity = parameters.unbind(-1)\n    positive, half_weights = parameters.new_tensor(_NODES), parameters.new_tensor(_WEIGHTS) / 2\n    nodes = torch.cat(((1-positive)/2, (1+positive)/2))\n    weights = torch.cat((half_weights, half_weights))\n    s2, rate = sigma.square(), r+liquidity\n    a = (r-delta-s2/2)/s2\n    z, h = torch.sqrt(a.square()+2*r/s2), torch.sqrt(a.square()+2*rate/s2)\n    gamma = z+a\n    eta = 2*r/(s2*gamma)\n    scale = sigma*torch.sqrt(maturity)\n    p, w = principal/maturity, coupon/(maturity*rate)\n    d = torch.exp(-rate*maturity)*(p-w)\n    l = (1-tax)*coupon-torch.expm1(-rate*maturity)*(p-w)\n    s_flow = coupon-torch.expm1(-rate*maturity)*(p-w)\n\n    def tail(root, y):\n        endpoints = torch.stack((y, -y), -1)\n        root, scale_q = root[..., None, None], scale[..., None, None]\n        at = -root + nodes*(root+endpoints[..., None])\n        argument = at*scale_q\n        density = torch.exp(-.5*argument.square())/math.sqrt(2*math.pi)\n        integrand = scale_q*density + at*scale_q.square()*_cdf(-root*scale_q)*torch.exp(\n            .5*(root-at)*(root+at)*scale_q.square())\n        return (integrand*weights).sum(dim=(-1, -2))\n\n    ur, tr, uq, tq = tail(z,a), tail(z,h), tail(h,a), tail(h,h)\n    recovery = (s_flow/(h-a)+d*uq+w*tq)/(.5*s2*(1+h+a)+tq/maturity)\n    boundary = (l/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))\n    alpha, infinity = recovery/boundary, s_flow/rate\n    tolerance = 64*torch.finfo(parameters.dtype).eps*(1+boundary.abs()+recovery.abs()+principal+coupon)\n    constraints = torch.stack((boundary-recovery, recovery, infinity, p-recovery/maturity,\n        w-recovery/maturity, p-recovery/maturity+(1-tax)*coupon-delta*boundary,\n        p-recovery/maturity+coupon-(liquidity+delta)*recovery), -1)\n    _require(torch.isfinite(constraints) & (constraints > tolerance[..., None]),\n             \"dual-contact sufficient inequalities failed\")\n    return (boundary, alpha, recovery, infinity, a, z, h, s2, scale, p, w, d,\n            delta, tax, coupon, maturity, nodes, weights)\n\n\ndef _channels(model, x):\n    _tensor_contract(x)\n    if not x.numel():\n        raise ValueError(\"expected a nonempty log-margin tensor\")\n    _require(torch.isfinite(x) & (x >= -.1) & (x <= .3), \"log-margin outside [-0.1, 0.3]\")\n    (boundary, alpha, recovery, infinity, a, z, h, s2, scale, p, w, d,\n     delta, tax, coupon, maturity, nodes, weights) = model\n    positive = torch.clamp_min(x, 0)\n    at = positive[..., None]*nodes\n    gap = positive[..., None]-at\n    aq, hq, sq = a[..., None], h[..., None], scale[..., None]\n    f = _cdf(-at/sq-aq*sq)+torch.exp(-2*aq*at)*_cdf(-at/sq+aq*sq)\n    g = torch.exp((-aq+hq)*at)*_cdf(-at/sq-hq*sq)+torch.exp((-aq-hq)*at)*_cdf(-at/sq+hq*sq)\n    bond = w[..., None]+d[..., None]*(1-f)+(recovery/maturity-w)[..., None]*g\n    flow = (delta*boundary)[..., None]*torch.exp(at)-((1-tax)*coupon+p)[..., None]+bond\n    eq_kernel = torch.exp(-(z+a)[..., None]*gap)*torch.expm1(2*z[..., None]*gap)\n    equity = -positive/(z*s2)*(eq_kernel*flow*weights).sum(-1)\n    decay = torch.exp(-(h+a)*positive)\n    debt_kernel = torch.exp(-(h+a)[..., None]*gap)*torch.expm1(2*h[..., None]*gap)\n    debt = recovery*decay+recovery*(1+h+a)/(2*h)*decay*torch.expm1(2*h*positive)\n    debt -= positive/(h*s2)*(debt_kernel*((coupon+p)[..., None]-bond)*weights).sum(-1)\n    equity = torch.where(x <= 0, torch.zeros_like(x), equity)\n    debt = torch.where(x <= 0, recovery*torch.exp(x), debt)\n    output = torch.stack(torch.broadcast_tensors(boundary, alpha, equity/boundary, 1-debt/infinity), -1)\n    _require(torch.isfinite(output), \"nonfinite contact tensor output\")\n    return output\n\n\ndef contact_values(coordinates):\n    \"\"\"Input [...,9] -> [...,4], with all physical and state autograd paths.\"\"\"\n    _tensor_contract(coordinates)\n    if coordinates.ndim < 1 or coordinates.shape[-1] != 9 or not coordinates.numel():\n        raise ValueError(\"expected nonempty [...,9] contact coordinates\")\n    return _channels(_model(coordinates[..., :8]), coordinates[..., 8])\n\n\ndef asset_values(parameters, assets):\n    \"\"\"Broadcast free parameters [...,8] and V; include endogenous B/alpha chains.\n\n    Shared physical parameters are evaluated once before broadcasting margins.\n    The returned first derivatives are two-sided at V=B inside the local box.\n    \"\"\"\n    _tensor_contract(assets)\n    if parameters.device != assets.device:\n        raise ValueError(\"physical parameters and assets must share a device\")\n    _require(torch.isfinite(assets) & (assets > 0), \"assets must be finite and positive\")\n    model = _model(parameters)\n    return _channels(model, torch.log(assets/model[0]))\n"},"research/hcsn_free_boundary_20261214/polynomial_contact.py":{"sha256":"954db98baf29a9ff55e0297561a6c0c0f5ec5f875e5f1e224f4fa9f305cc9693","text":"\"\"\"Research FP64 candidate: closed boundary and Taylor channel approximation.\n\nDegree 16 admits [-.08,.08]; degree 32 admits [-.1,.3]. This separate candidate\ndoes not replace the old API. Truncation/rounding proofs and device qualification\nmust be distinguished from finite sampled comparisons.\n\"\"\"\nimport math\nfrom pathlib import Path\nimport sys\n\nimport torch\n\nKERNEL = Path(__file__).resolve().parents[2] / \"tools/hcsn/native_contact_20261213/tensor_kernel.py\"\nsys.path.insert(0, str(KERNEL.parent))\nfrom tensor_kernel import LOWER, UPPER, _cdf, _require, _tensor_contract\n\n\ndef closed_model(parameters):\n    _tensor_contract(parameters)\n    if parameters.ndim < 1 or parameters.shape[-1] != 8 or not parameters.numel():\n        raise ValueError(\"expected nonempty [...,8] physical parameters\")\n    _require(torch.isfinite(parameters) & (parameters >= parameters.new_tensor(LOWER))\n             & (parameters <= parameters.new_tensor(UPPER)), \"physical profile\")\n    r, delta, tax, coupon, principal, sigma, liquidity, maturity = parameters.unbind(-1)\n    s2, rate = sigma.square(), r+liquidity\n    a = (r-delta-s2/2)/s2\n    z, h = torch.sqrt(a.square()+2*r/s2), torch.sqrt(a.square()+2*rate/s2)\n    gamma = z+a\n    eta, scale = 2*r/(s2*gamma), sigma*torch.sqrt(maturity)\n    p, w = principal/maturity, coupon/(maturity*rate)\n    d = torch.exp(-rate*maturity)*(p-w)\n    flow = coupon-torch.expm1(-rate*maturity)*(p-w)\n    equity_flow = (1-tax)*coupon-torch.expm1(-rate*maturity)*(p-w)\n    def tail(root, y, equal=False):\n        scaled = root*scale\n        factor = _cdf(-scaled)*torch.exp(.5*(root-y)*(root+y)*scale.square())\n        first = (_cdf(y*scale)-factor)/(root+y)\n        if equal:\n            second = scale*torch.exp(-.5*scaled.square())/math.sqrt(2*math.pi)-root*scale.square()*_cdf(-scaled)\n        else:\n            second = (_cdf(-y*scale)-factor)/(root-y)\n        return first+second\n    ur, tr, uq, tq = tail(z,a), tail(z,h), tail(h,a), tail(h,h,equal=True)\n    recovery = (flow/(h-a)+d*uq+w*tq)/(.5*s2*(1+h+a)+tq/maturity)\n    boundary = (equity_flow/eta+d*ur+(w-recovery/maturity)*tr)*2/(s2*(gamma+1))\n    alpha, infinity = recovery/boundary, flow/rate\n    tolerance = 64*torch.finfo(parameters.dtype).eps*(1+boundary.abs()+recovery.abs()+principal+coupon)\n    constraints = torch.stack((boundary-recovery,recovery,infinity,p-recovery/maturity,\n        w-recovery/maturity,p-recovery/maturity+(1-tax)*coupon-delta*boundary,\n        p-recovery/maturity+coupon-(liquidity+delta)*recovery),-1)\n    _require(torch.isfinite(constraints) & (constraints > tolerance[...,None]), \"contact inequalities\")\n    empty = parameters.new_empty(0)\n    return (boundary,alpha,recovery,infinity,a,z,h,s2,scale,p,w,d,\n            delta,tax,coupon,maturity,empty,empty)\n\n\ndef prepare(parameters, degree=32):\n    if degree not in (16,32):\n        raise ValueError(\"only separately declared degree profiles are admitted\")\n    model = closed_model(parameters)\n    boundary, _, recovery, _, a, _, h, s2, scale, p, w, d, delta, tax, coupon, maturity = model[:16]\n    r, rate = parameters[...,0], parameters[...,0]+parameters[...,6]\n    zero = torch.zeros_like(a)\n    exponent = torch.stack((zero,-2*a,-a+h,-a-h),-1)\n    c = torch.stack((-a*scale,a*scale,-h*scale,h*scale),-1)\n    b = -1/scale[...,None]\n    g = _cdf(c)\n    density = b*torch.exp(-.5*c.square())/math.sqrt(2*math.pi)\n    previous_density = torch.zeros_like(density)\n    density_linear = exponent-c*b\n    weights = torch.stack((-d,-d,recovery/maturity-w,recovery/maturity-w),-1)\n    bonds = [(weights*g).sum(-1)+w+d]\n    # g'=k*g+b*phi(c)*exp((k-c*b)x-b^2*x^2/2).\n    for order in range(1,degree-1):\n        g = (exponent*g+density)/order\n        density, previous_density = ((density_linear*density-b.square()*previous_density)/order,density)\n        bonds.append((weights*g).sum(-1))\n    equity, debt = [zero,zero], [recovery,recovery]\n    exp_coefficient = torch.ones_like(a)\n    for order in range(degree-1):\n        if order:\n            exp_coefficient = exp_coefficient/order\n        equity_source = delta*boundary*exp_coefficient+bonds[order]\n        debt_source = -bonds[order]\n        if order == 0:\n            equity_source = equity_source-((1-tax)*coupon+p)\n            debt_source = debt_source+coupon+p\n        denominator = .5*s2*(order+2)*(order+1)\n        equity.append((r*equity[order]-s2*a*(order+1)*equity[order+1]-equity_source)/denominator)\n        debt.append((rate*debt[order]-s2*a*(order+1)*debt[order+1]-debt_source)/denominator)\n    return (*model,torch.stack(equity,-1)/boundary[...,None],torch.stack(debt,-1),degree)\n\n\ndef channels(model, margin):\n    _tensor_contract(margin)\n    degree = model[-1]\n    low, high = (-.08,.08) if degree == 16 else (-.1,.3)\n    if not margin.numel():\n        raise ValueError(\"empty margins\")\n    _require(torch.isfinite(margin) & (margin >= low) & (margin <= high), \"Taylor margin profile\")\n    boundary, alpha, recovery, infinity = model[:4]\n    positive = torch.clamp_min(margin,0)\n    a_coefficients, m_coefficients = model[-3:-1]\n    call = a_coefficients[...,-1]+torch.zeros_like(margin)\n    for order in range(degree-1,1,-1):\n        call = call*positive+a_coefficients[...,order]\n    call = call*positive.square()\n    debt = m_coefficients[...,-1]+torch.zeros_like(margin)\n    for order in range(degree-1,-1,-1):\n        debt = debt*positive+m_coefficients[...,order]\n    call = torch.where(margin <= 0,torch.zeros_like(margin),call)\n    debt = torch.where(margin <= 0,recovery*torch.exp(margin),debt)\n    output = torch.stack(torch.broadcast_tensors(boundary,alpha,call,1-debt/infinity),-1)\n    _require(torch.isfinite(output), \"nonfinite Taylor output\")\n    return output\n\n\ndef contact_values(coordinates, degree=32):\n    if coordinates.ndim < 1 or coordinates.shape[-1] != 9:\n        raise ValueError(\"expected [...,9] coordinates\")\n    return channels(prepare(coordinates[...,:8],degree),coordinates[...,8])\n"},"research/hcsn_free_boundary_20261214/recall_benchmark.py":{"sha256":"68d92961b63e277afa47e4253e247b6a9ae8ccb4d178eea0f6d0d2a90c49a74c","text":"\"\"\"Predeclared independent recall; gated recurrence, not an exact neural ODE.\"\"\"\nimport argparse\nimport hashlib\nimport json\nfrom pathlib import Path\nimport sys\nimport time\n\nimport numpy as np\nimport torch\nfrom torch import nn\nfrom torch.nn import functional as functional\n\nROOT = Path(__file__).resolve().parents[2]\nHERE = Path(__file__).resolve().parent\nKERNEL = ROOT / \"tools/hcsn/native_contact_20261213/tensor_kernel.py\"\nsys.path.insert(0, str(KERNEL.parent))\nimport tensor_kernel as contact\n\n\ndef digest(path):\n    return hashlib.sha256(path.read_bytes()).hexdigest()\n\n\ndef datasets(seed, config):\n    result = {}\n    for offset, name in enumerate((\"train\", \"test\", \"long\", \"noise\")):\n        rng = np.random.default_rng(seed + 10000 * (offset + 1))\n        rows = config[\"training_rows\"] if name == \"train\" else config[\"evaluation_rows\"]\n        length = config[\"long_evaluation_length\"] if name == \"long\" else config[\"training_length\"]\n        values = rng.uniform(-1, 1, (rows, length))\n        indices = np.stack((rng.integers(0, length // 4, rows),\n                            rng.integers(length // 2, 3 * length // 4, rows)), -1)\n        target = values[np.arange(rows)[:, None], indices]\n        marks = np.zeros_like(values)\n        marks[np.arange(rows)[:, None], indices] = 1\n        noise = config[\"noisy_evaluation_noise\"] if name == \"noise\" else config[\"training_observation_noise\"]\n        observed = values + noise * rng.normal(size=values.shape)\n        intervals = rng.uniform(*config[\"interval_range\"], size=values.shape)\n        if name == \"long\":\n            intervals *= config[\"long_evaluation_interval_multiplier\"]\n        result[name] = (torch.tensor(np.stack((observed, marks, intervals), -1)), torch.tensor(target))\n    return result\n\n\nclass RecallModel(nn.Module):\n    def __init__(self, arm, config):\n        super().__init__()\n        self.arm, self.ridge = arm, arm.endswith(\"_ridge\")\n        self.units = config[\"gru_hidden_units\"] if arm == \"gru_bp\" else config[\"hidden_units\"]\n        d = self.units\n        if arm == \"gru_bp\":\n            self.gru = nn.GRUCell(3, d)\n        else:\n            self.drive, self.rate = nn.Linear(d + 2, d), nn.Linear(d + 2, d)\n            self.channel_weights = nn.Parameter(torch.tensor([[1., -1.]]).expand(d, 2).clone())\n            self.physical_q = nn.Parameter(torch.zeros(d))\n            self.register_buffer(\"base_physical\", (torch.tensor(contact.LOWER) + torch.tensor(contact.UPPER)) / 2)\n            self.register_buffer(\"base_boundary\", contact._model(self.base_physical)[0].detach())\n            physical = self.base_physical.detach().clone().requires_grad_()\n            slope = torch.autograd.grad(torch.log(contact._model(physical)[0]), physical)[0][6] * .0004\n            self.register_buffer(\"linear_boundary_slope\", slope.detach())\n            with torch.no_grad():\n                self.rate.bias.fill_(-1.5)\n        weights = torch.randn(d + 1, 2) * .1\n        if self.ridge:\n            self.register_buffer(\"readout\", weights)\n        else:\n            self.readout = nn.Parameter(weights)\n\n    def features(self, inputs):\n        h = inputs.new_zeros(inputs.shape[0], self.units)\n        if self.arm == \"gru_bp\":\n            for sample in inputs.unbind(1):\n                h = self.gru(sample, h)\n        else:\n            physical = self.base_physical.expand(self.units, 8).clone()\n            physical[:, 6] = .035 + .0004 * torch.tanh(self.physical_q)\n            model = contact._model(physical)\n            boundary, _, recovery, infinity = model[:4]\n            offset = (torch.log(boundary / self.base_boundary) if \"_endogenous_\" in self.arm\n                      else self.linear_boundary_slope * torch.tanh(self.physical_q))\n            delta, tax, coupon, maturity = model[12:16]\n            kappa = ((1-tax)*coupon + model[9] - recovery/maturity - delta*boundary) / (model[7]*boundary)\n            risk_zero = 1 - recovery/infinity\n            for sample in inputs.unbind(1):\n                context = torch.cat((sample[:, :2], h), -1)\n                margin = .07 * torch.tanh(self.drive(context)) - offset\n                if self.arm.startswith(\"financial\"):\n                    values = contact._channels(model, margin)\n                    call, risk = values[..., 2], values[..., 3]\n                else:\n                    call = kappa * torch.clamp_min(margin, 0).square()\n                    risk = 1 - recovery/infinity * torch.exp(margin)\n                channels = torch.stack((call / .02, (risk-risk_zero) / .06), -1)\n                candidate = torch.tanh((channels*self.channel_weights).sum(-1))\n                fraction = -torch.expm1(-sample[:, 2:3]*functional.softplus(self.rate(context)))\n                h = h + fraction*(candidate-h)\n        return torch.cat((h, torch.ones_like(h[:, :1])), -1)\n\n\ndef ridge_head(h, y, strength):\n    return torch.linalg.solve(h.T@h + strength*torch.eye(h.shape[1], dtype=h.dtype), h.T@y)\n\n\ndef packed_state(model):\n    state = {name: {\"shape\": list(v.shape), \"values\": v.detach().reshape(-1).tolist()}\n             for name, v in model.state_dict().items()}\n    payload = json.dumps(state, sort_keys=True, separators=(\",\", \":\"), allow_nan=False).encode()\n    return state, hashlib.sha256(payload).hexdigest()\n\n\ndef run_one(seed, arm, mode, config, data):\n    setup_start = time.perf_counter()\n    torch.manual_seed(seed)\n    model = RecallModel(arm, config)\n    _, initial_hash = packed_state(model)\n    optimizer = torch.optim.Adam(model.parameters(), lr=config[\"learning_rate\"])\n    setup_seconds = time.perf_counter()-setup_start\n    inputs, targets = data[\"train\"]\n    strength, n = config[\"ridge_lambda_squared_sum\"], inputs.shape[0]\n    steps = config[\"equal_step_budget\"] if mode == \"steps\" else config[\"wall_mode_max_steps\"]\n    start = time.perf_counter()\n    clipped, losses, gradient_counts = 0, [], []\n    failure, completed = None, 0\n    try:\n        for step in range(steps):\n            optimizer.zero_grad(set_to_none=True)\n            h = model.features(inputs)\n            if model.ridge:\n                with torch.no_grad():\n                    model.readout.copy_(ridge_head(h.detach(), targets, strength))\n            residual = h@model.readout-targets\n            loss = (residual.square().sum()+strength*model.readout.square().sum())/n\n            if not torch.isfinite(loss):\n                raise ArithmeticError(\"nonfinite objective\")\n            loss.backward()\n            gradients = [p.grad for p in model.parameters() if p.grad is not None]\n            if not all(bool(torch.isfinite(g).all()) for g in gradients):\n                raise ArithmeticError(\"nonfinite gradient\")\n            gradient_counts.append(sum(g.numel() for g in gradients))\n            norm = nn.utils.clip_grad_norm_(model.parameters(), config[\"gradient_norm_limit\"])\n            clipped += int(norm > config[\"gradient_norm_limit\"])\n            optimizer.step()\n            completed += 1\n            if step == 0 or (step+1) % 25 == 0:\n                losses.append({\"completed_update\": step+1, \"pre_update_objective\": float(loss.detach())})\n            if mode == \"wall\" and time.perf_counter()-start >= config[\"equal_wall_budget_seconds\"]:\n                break\n        with torch.no_grad():\n            h = model.features(inputs)\n            if model.ridge:\n                model.readout.copy_(ridge_head(h, targets, strength))\n            residual = h@model.readout-targets\n            final_objective = float((residual.square().sum()+strength*model.readout.square().sum())/n)\n            stationarity = float((h.T@residual+strength*model.readout).abs().max())\n    except (ValueError, ArithmeticError, RuntimeError) as error:\n        failure = {\"type\": type(error).__name__, \"message\": str(error)}\n        final_objective, stationarity = None, None\n    train_seconds = time.perf_counter()-start\n    metrics, evaluation_start = {}, time.perf_counter()\n    if failure is None:\n        with torch.no_grad():\n            for name, (x, y) in data.items():\n                prediction = model.features(x)@model.readout\n                error = prediction-y\n                metrics[name] = {\"mse\": float(error.square().mean()),\n                    \"mse_by_output\": error.square().mean(0).tolist(), \"mae\": float(error.abs().mean()),\n                    \"sign_agreement\": float(((prediction >= 0) == (y >= 0)).double().mean())}\n    evaluation_seconds = time.perf_counter()-evaluation_start\n    state, state_hash = packed_state(model)\n    independent = sum(p.numel() for p in model.parameters())\n    derived = model.readout.numel() if model.ridge else 0\n    return {\"seed\": seed, \"arm\": arm, \"budget\": mode, \"completed_updates\": completed,\n        \"setup_seconds\": setup_seconds, \"training_seconds\": train_seconds, \"evaluation_seconds\": evaluation_seconds,\n        \"wall_budget_overshoot_seconds\": max(0, train_seconds-config[\"equal_wall_budget_seconds\"]) if mode == \"wall\" else None,\n        \"independent_optimized_parameters\": independent, \"derived_parameters\": derived,\n        \"total_parameters\": independent+derived, \"gradient_parameters_min\": min(gradient_counts, default=0),\n        \"gradient_parameters_max\": max(gradient_counts, default=0), \"gradient_clipping_count\": clipped,\n        \"failure\": failure, \"final_objective\": final_objective, \"readout_stationarity_max\": stationarity,\n        \"loss_samples\": losses, \"metrics\": metrics, \"initial_state_sha256\": initial_hash,\n        \"final_state_sha256\": state_hash, \"final_state\": state}\n\n\ndef validation(config):\n    data = datasets(config[\"seeds\"][0], config)\n    torch.manual_seed(config[\"seeds\"][0])\n    model = RecallModel(\"financial_endogenous_ridge\", config)\n    x, y = (v[:9] for v in data[\"train\"])\n    h = model.features(x)\n    w = ridge_head(h, y, config[\"ridge_lambda_squared_sum\"])\n    def objective(w):\n        return ((h@w-y).square().sum()+config[\"ridge_lambda_squared_sum\"]*w.square().sum())/len(y)\n    full = torch.autograd.grad(objective(w), tuple(model.parameters()), retain_graph=True)\n    envelope = torch.autograd.grad(objective(w.detach()), tuple(model.parameters()))\n    error = max(float(((a-b).abs()/(1+b.abs())).max()) for a,b in zip(full, envelope))\n    initial_hashes = []\n    for arm in config[\"arms\"][:5]:\n        torch.manual_seed(config[\"seeds\"][0])\n        initial_hashes.append(packed_state(RecallModel(arm, config))[1])\n    checks = {\"kernel_identity\": digest(KERNEL) == \"46299907b5e98541b8763048ef8c10fcb6e50cbe32c8e4f6444c1ba9ddc3b8d3\",\n        \"recurrence_ridge_envelope_gradient\": error < 1e-10,\n        \"matched_initial_state\": len(set(initial_hashes)) == 1,\n        \"independent_train_test_arrays\": not torch.equal(data[\"train\"][0], data[\"test\"][0][:len(data[\"train\"][0])]),\n        \"two_marked_values\": all(bool((v[0][..., 1].sum(1) == 2).all()) for v in data.values())}\n    return {\"checks\": checks, \"status\": \"pass\" if all(checks.values()) else \"fail\",\n            \"envelope_gradient_max_scaled_error\": error}\n\n\ndef main():\n    parser = argparse.ArgumentParser(description=__doc__)\n    parser.add_argument(\"--output\", type=Path, required=True)\n    parser.add_argument(\"--validate-only\", action=\"store_true\")\n    args = parser.parse_args()\n    if args.output.exists():\n        raise FileExistsError(\"evidence output must be new\")\n    config_path = HERE / \"recall_protocol.json\"\n    config = json.loads(config_path.read_text())\n    torch.set_default_dtype(torch.float64)\n    torch.set_num_threads(config[\"torch_threads\"])\n    torch.use_deterministic_algorithms(True)\n    receipt = {\"protocol\": config, \"validation\": validation(config), \"torch\": torch.__version__,\n        \"numpy\": np.__version__, \"sources\": {str(p.relative_to(ROOT)): digest(p)\n          for p in [Path(__file__).resolve(), config_path, KERNEL]}, \"runs\": []}\n    if receipt[\"validation\"][\"status\"] != \"pass\":\n        args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+\"\\n\")\n        raise SystemExit(\"mechanism checks failed\")\n    if not args.validate_only:\n        for index, seed in enumerate(config[\"seeds\"]):\n            data = datasets(seed, config)\n            arms = config[\"arms\"][index:]+config[\"arms\"][:index]\n            for mode in (\"steps\", \"wall\"):\n                for arm in arms:\n                    record = run_one(seed, arm, mode, config, data)\n                    receipt[\"runs\"].append(record)\n                    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+\"\\n\")\n                    print(json.dumps({k:record[k] for k in [\"seed\", \"arm\", \"budget\", \"completed_updates\", \"training_seconds\", \"failure\", \"metrics\"]}), flush=True)\n    receipt[\"completed\"] = len(receipt[\"runs\"]) == len(config[\"seeds\"])*len(config[\"arms\"])*2\n    args.output.write_text(json.dumps(receipt, indent=2, allow_nan=False)+\"\\n\")\n    print(json.dumps({\"validation\": receipt[\"validation\"], \"runs\": len(receipt[\"runs\"]), \"completed\": receipt[\"completed\"]}), flush=True)\n\n\nif __name__ == \"__main__\":\n    main()\n"},"research/hcsn_free_boundary_20261214/recall_protocol.json":{"sha256":"947a06f919174ee79ceb760f7901fcc4a1b5eb03b8ce8ff14c59762de3078ffc","text":"{\n  \"version\": \"hcsn-independent-recall-v1\",\n  \"declared_utc\": \"2026-12-14T05:24:43Z\",\n  \"task\": \"retrieve the two marked noisy scalar observations in chronological order\",\n  \"target_origin\": \"independent uniform random values; no financial or neural teacher\",\n  \"seeds\": [2026121401, 2026121402, 2026121403],\n  \"training_rows\": 256,\n  \"evaluation_rows\": 512,\n  \"training_length\": 12,\n  \"long_evaluation_length\": 24,\n  \"training_observation_noise\": 0.02,\n  \"noisy_evaluation_noise\": 0.10,\n  \"interval_range\": [0.5, 1.5],\n  \"long_evaluation_interval_multiplier\": 2.0,\n  \"hidden_units\": 8,\n  \"gru_hidden_units\": 7,\n  \"dtype\": \"float64\",\n  \"device\": \"cpu\",\n  \"torch_threads\": 1,\n  \"learning_rate\": 0.01,\n  \"gradient_norm_limit\": 5.0,\n  \"ridge_lambda_squared_sum\": 0.2,\n  \"training_objective\": \"(sum squared residuals + lambda * sum squared readout weights including bias) / training_rows\",\n  \"equal_step_budget\": 150,\n  \"equal_wall_budget_seconds\": 10.0,\n  \"wall_mode_max_steps\": 20000,\n  \"arms\": [\"financial_endogenous_bp\", \"financial_linear_bp\", \"local_endogenous_bp\", \"local_linear_bp\", \"financial_endogenous_ridge\", \"gru_bp\"],\n  \"metrics\": [\"per-output test MSE\", \"mean test MSE\", \"test MAE\", \"sign agreement\", \"completed updates\", \"training wall seconds\", \"evaluation wall seconds\", \"parameter roles\", \"gradient clipping count\", \"failure count\"],\n  \"evaluation_use\": \"terminal evaluation only; no validation tuning or checkpoint selection\",\n  \"wall_budget_policy\": \"complete the current optimizer update, then stop at the first measured budget crossing; report overshoot; include fresh final ridge re-encoding and solve in total training cost\",\n  \"order\": \"seed-specific deterministic rotation of arms; both budgets reset identical initialization\",\n  \"scope\": \"small CPU local-profile diagnostic; no optimized Transformer, SSM, SNN, biological spiking, energy, large-model or CUDA throughput claim\",\n  \"limitations\": \"only liquidity varies inside the previously qualified narrow physical box; the ordinary log-boundary is a first-order matched replacement; local channels retain boundary-contact coefficients from the physical model; all arms use a common newly designed gated recurrence, not the previously interval-certified spiking flow\"\n}\n"}}
PROTOCOL = {
    "version": "hcsn-polynomial-cuda-v1",
    "dtype": "float64", "device": "cuda:0", "accelerator": "T4",
    "seed": 2026121404, "warmup_rounds": 3, "timed_rounds": 6,
    "point_batches": [32, 256], "preparation_batches": [8, 256],
    "recurrent_batch": 128, "recurrent_steps": 12, "recurrent_hidden_units": 8,
    "science_budget_seconds": 180,
    "timing": "perf_counter around full eager call and CUDA synchronize; interleaved deterministic variant rotation",
    "setup_policy": "coefficient/model preparation is inside every complete contact and recurrent forward/backward call; separate preparation-only forward observations also retained",
    "recurrent_objective": "same fixed weights, ordinary trainable readout, squared task loss and readout ridge penalty; gradients for all independent parameters; no optimizer update or training quality claim",
    "thresholds": {"boundary_absolute": 1e-10, "other_values_absolute": 1e-12,
                   "jacobian_scaled": 1e-9, "near_call_relative": 1e-10,
                   "recurrent_features_absolute": 1e-11, "recurrent_gradient_scaled": 1e-9},
    "timing_scope": "single owned GPU session, six samples per variant; not a throughput guarantee or training speedup claim",
}


def main():
    started = time.monotonic()
    report = {"schema": "hcsn-polynomial-cuda-qualification-v1", "request_id": REQUEST_ID,
              "harness_sha256": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
              "protocol": PROTOCOL, "source_hashes": {p: v["sha256"] for p, v in SOURCES.items()},
              "candidate_was_uncommitted_when_frozen": True,
              "python": platform.python_version(), "checks": [], "timings": [],
              "uniform_domain_certificate": False, "fp32_qualified": False,
              "model_quality_claim": False, "large_model_training_speedup_claim": False}
    staging = None
    try:
        os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
        import numpy as np
        import torch
        torch.set_default_dtype(torch.float64)
        torch.set_num_threads(2)
        torch.use_deterministic_algorithms(True)
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA_NOT_AVAILABLE")
        device = torch.device(PROTOCOL["device"])
        prop = torch.cuda.get_device_properties(device)
        if "T4" not in prop.name:
            raise RuntimeError("T4_NOT_OBSERVED")
        report.update(torch_version=torch.__version__, numpy_version=np.__version__,
                      cuda_runtime=torch.version.cuda,
                      device={"name": prop.name, "compute_capability": [prop.major, prop.minor],
                              "total_memory_bytes": prop.total_memory,
                              "multiprocessor_count": prop.multi_processor_count})
        torch.backends.cuda.matmul.allow_tf32 = False
        staging = tempfile.TemporaryDirectory(prefix="hcsn-pinned-polynomial-")
        root = pathlib.Path(staging.name)
        for relative, source in SOURCES.items():
            content = source["text"].encode()
            if hashlib.sha256(content).hexdigest() != source["sha256"]:
                raise RuntimeError("SOURCE_SHA_MISMATCH:" + relative)
            destination = root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        def module(name, relative):
            spec = importlib.util.spec_from_file_location(name, root / relative)
            value = importlib.util.module_from_spec(spec)
            sys.modules[name] = value
            spec.loader.exec_module(value)
            return value
        old = module("tensor_kernel", "tools/hcsn/native_contact_20261213/tensor_kernel.py")
        new = module("polynomial_contact", "research/hcsn_free_boundary_20261214/polynomial_contact.py")
        recall = module("recall_benchmark", "research/hcsn_free_boundary_20261214/recall_benchmark.py")
        config = json.loads(SOURCES["research/hcsn_free_boundary_20261214/recall_protocol.json"]["text"])

        def budget():
            if time.monotonic() - started > PROTOCOL["science_budget_seconds"]:
                raise RuntimeError("SCIENCE_TIME_BUDGET_EXCEEDED")

        def append(name, passed, **details):
            report["checks"].append({"name": name, "passed": bool(passed), **details})
            budget()

        def value_jac(fn, points):
            q = points.detach().clone().requires_grad_(True)
            value = fn(q)
            jac = torch.stack([torch.autograd.grad(value[:, i].sum(), q, retain_graph=i < 3)[0]
                               for i in range(4)], 1)
            return value.detach(), jac.detach()

        low, high = torch.tensor(old.LOWER), torch.tensor(old.UPPER)
        generator = torch.Generator(device="cpu").manual_seed(PROTOCOL["seed"])
        bits = torch.tensor([[float((i >> j) & 1) for j in range(8)] for i in range(256)])
        physical = low + (high-low) * torch.cat((bits, torch.rand((64,8), generator=generator)), 0)
        profiles = [(16,[-.08,-.01,0.,1e-12,1e-8,1e-5,.001,.01,.04,.08]),
                    (32,[-.1,-.01,0.,1e-12,1e-8,1e-5,.001,.01,.04,.12,.2,.3])]
        limits = PROTOCOL["thresholds"]
        for degree, margins in profiles:
            x = torch.tensor(margins)
            points = torch.cat((physical[:,None,:].expand(-1,len(x),-1),
                                x[None,:,None].expand(len(physical),-1,-1)), -1).reshape(-1,9).to(device)
            reference,j0 = value_jac(old.contact_values, points)
            candidate,j1 = value_jac(lambda q:new.contact_values(q,degree), points)
            errors = (candidate-reference).abs().amax(0)
            jerror = float(((j1-j0).abs()/(1+j0.abs())).max().cpu())
            small = (points[:,8] > 0) & (points[:,8] <= 1e-5)
            near = float((candidate[small,2]/reference[small,2]-1).abs().max().cpu())
            finite = bool(torch.isfinite(candidate).all() and torch.isfinite(j1).all())
            passed = finite and float(errors[0]) <= limits["boundary_absolute"] and bool(
                (errors[1:] <= limits["other_values_absolute"]).all()) and jerror <= limits["jacobian_scaled"] and near <= limits["near_call_relative"]
            append("degree_"+str(degree)+"_full_values_jacobian_and_near_contact", passed,
                   degree=degree, points=len(points), jacobian_entries=j1.numel(), margins=margins,
                   max_absolute_value_errors=errors.cpu().tolist(),
                   max_scaled_jacobian_error=jerror, max_near_contact_call_relative_error=near)
            del points, reference, candidate, j0, j1
        # Benchmark helper: balanced cyclic variant order; no cached preparation.
        def bench(name, variants, metadata):
            labels = list(variants)
            for round_index in range(PROTOCOL["warmup_rounds"]):
                order = labels[round_index % len(labels):] + labels[:round_index % len(labels)]
                for label in order:
                    out = variants[label]()
                    torch.cuda.synchronize()
                    del out
            observed = {label: [] for label in labels}
            for round_index in range(PROTOCOL["timed_rounds"]):
                order = labels[round_index % len(labels):] + labels[:round_index % len(labels)]
                for label in order:
                    torch.cuda.synchronize()
                    baseline = torch.cuda.memory_allocated()
                    torch.cuda.reset_peak_memory_stats()
                    before = time.perf_counter()
                    out = variants[label]()
                    torch.cuda.synchronize()
                    seconds = time.perf_counter()-before
                    peak = torch.cuda.max_memory_allocated()
                    observed[label].append({"seconds": seconds, "peak_allocated_bytes": peak,
                                            "incremental_peak_allocated_bytes": peak-baseline})
                    del out
            summary = {label: {"median_seconds": statistics.median(v["seconds"] for v in values),
                               "min_seconds": min(v["seconds"] for v in values),
                               "max_seconds": max(v["seconds"] for v in values),
                               "samples": values} for label,values in observed.items()}
            old_median = summary["original"]["median_seconds"]
            for label in labels:
                summary[label]["original_median_over_this_median"] = old_median/summary[label]["median_seconds"]
            report["timings"].append({"name": name, **metadata, "variants": summary})
            budget()

        def setup_call(parameters, degree):
            with torch.no_grad():
                return old._model(parameters) if degree is None else new.prepare(parameters, degree)
        for batch in PROTOCOL["preparation_batches"]:
            p = (low + (high-low)*torch.rand((batch,8),generator=generator)).to(device)
            variants = {"original":lambda p=p:setup_call(p,None),
                        "polynomial_16":lambda p=p:setup_call(p,16),
                        "polynomial_32":lambda p=p:setup_call(p,32)}
            bench("preparation_forward", variants, {"physical_parameter_rows": batch,
                  "includes_coefficient_preparation": True, "backward": False})

        weight = torch.tensor([.01,1.,1.,1.],device=device)
        def contact_call(points, degree, backward):
            fn = old.contact_values if degree is None else lambda q:new.contact_values(q,degree)
            if not backward:
                with torch.no_grad():
                    return fn(points)
            q = points.detach().requires_grad_(True)
            y = fn(q)
            loss = (y*weight).square().mean()
            gradient = torch.autograd.grad(loss,q)[0]
            return y,gradient
        for degree,margins in profiles:
            for batch in PROTOCOL["point_batches"]:
                p = low+(high-low)*torch.rand((batch,8),generator=generator)
                lo,hi = (-.08,.08) if degree==16 else (-.1,.3)
                x = lo+(hi-lo)*torch.rand((batch,1),generator=generator)
                q = torch.cat((p,x),-1).to(device)
                for backward in (False,True):
                    variants={"original":lambda q=q,b=backward:contact_call(q,None,b),
                              "polynomial_"+str(degree):lambda q=q,d=degree,b=backward:contact_call(q,d,b)}
                    bench("complete_contact_forward_backward" if backward else "complete_contact_forward",
                          variants,{"degree_profile":degree,"rows":batch,
                          "includes_coefficient_preparation":True,"backward":backward})

        # The frozen CPU ridge helper allocates a CPU identity. It is not used or
        # silently patched here. This is an ordinary BP readout with a task loss.
        recall.contact = old
        torch.manual_seed(PROTOCOL["seed"])
        model = recall.RecallModel("financial_endogenous_bp",config).to(device)
        with torch.no_grad():
            model.physical_q.copy_(torch.linspace(-.4,.4,model.units,device=device))
        x,y = (v[:PROTOCOL["recurrent_batch"]].to(device) for v in recall.datasets(config["seeds"][0],config)["train"])
        if x.shape[1] != PROTOCOL["recurrent_steps"]:
            raise RuntimeError("RECURRENT_LENGTH_MISMATCH")
        parameters = tuple(model.parameters())
        def recurrent_call(degree, backward):
            recall.contact = old if degree is None else SimpleNamespace(LOWER=old.LOWER,UPPER=old.UPPER,
                _model=lambda p:new.prepare(p,degree),_channels=new.channels)
            if not backward:
                with torch.no_grad():
                    return model.features(x) @ model.readout
            features = model.features(x)
            residual = features@model.readout-y
            loss = (residual.square().sum()+config["ridge_lambda_squared_sum"]*model.readout.square().sum())/len(y)
            gradients = torch.autograd.grad(loss,parameters)
            return features.detach(),torch.cat([g.reshape(-1) for g in gradients]).detach()
        feature0,gradient0 = recurrent_call(None,True)
        for degree in (16,32):
            feature,gradient = recurrent_call(degree,True)
            fe = float((feature-feature0).abs().max().cpu())
            ge = float(((gradient-gradient0).abs()/(1+gradient0.abs())).max().cpu())
            append("degree_"+str(degree)+"_same_weight_12_step_forward_and_task_gradient",
                   fe<=limits["recurrent_features_absolute"] and ge<=limits["recurrent_gradient_scaled"],
                   degree=degree,batch=len(y),sequence_length=x.shape[1],hidden_units=model.units,
                   independent_gradient_entries=gradient.numel(),feature_max_abs_error=fe,gradient_max_scaled_error=ge,
                   readout="ordinary trainable BP head, not a ridge solve")
        for backward in (False,True):
            variants={"original":lambda b=backward:recurrent_call(None,b),
                      "polynomial_16":lambda b=backward:recurrent_call(16,b),
                      "polynomial_32":lambda b=backward:recurrent_call(32,b)}
            bench("shared_physical_12_step_forward_backward" if backward else "shared_physical_12_step_forward",
                  variants,{"batch":len(y),"sequence_length":x.shape[1],"hidden_units":model.units,
                  "backward":backward,"includes_coefficient_preparation":True,
                  "independent_parameters":sum(p.numel() for p in parameters)})
        recall.contact = old
        report["passed"] = all(c["passed"] for c in report["checks"])
        report["qualification_scope"] = "finite sampled old/new CUDA FP64 value and first derivative comparisons, complete eager per-call timing in one owned T4 session"
    except Exception as error:
        report.update(passed=False,error_type=type(error).__name__,error=str(error),traceback=traceback.format_exc())
    finally:
        if staging is not None:
            staging.cleanup()
    report["elapsed_seconds"] = time.monotonic()-started
    output = pathlib.Path(OUTPUT_NAME)
    output.write_text(json.dumps(report,sort_keys=True,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({"request_id":REQUEST_ID,"passed":report["passed"],"artifact":OUTPUT_NAME,
                      "artifact_sha256":hashlib.sha256(output.read_bytes()).hexdigest()}))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
