# 原始评分与 setup/H 单位接合

所有下列段落按原文件逐字切片；全文件在 source_originals 中保留，未执行/AST/import。

## A2 image/speech score

原成员：research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_models.py；8586 B / 815c5c6cbb34422069b2c81c035b26d57b80ba40ae96cebd6a987dac181b85a8

```python
def terminal(kind, reconstruction, target, lengths):
    if (reconstruction.device.type != "cpu" or reconstruction.dtype != torch.float64
            or reconstruction.shape != target.shape
            or not bool(torch.isfinite(reconstruction).all())):
        raise ValueError("original finite FP64 reconstruction")
    if kind == "image":
        if not bool(((reconstruction >= 0) & (reconstruction <= 1)).all()):
            raise ValueError("bounded image decoder")
        losses = (reconstruction - target).square().reshape(target.shape[0], -1).mean(1)
        y = -.25 - losses
    else:
        if not bool((reconstruction.abs() <= 1).all()):
            raise ValueError("bounded speech decoder")
        mask = torch.arange(4096)[None, :] < lengths[:, None]
        losses = ((reconstruction - target).square() * mask).sum(1) / lengths
        y = -.25 - .5 * losses
    if not bool(torch.isfinite(y).all()) or not bool(((y >= -2.25) & (y <= -.25)).all()):
        raise ValueError("fixed terminal continuation support")
    return y, losses
```

## A2 joint score

原成员：joint/composite_refinement.py；10348 B / f85071d42807b532c251b788cc22be0bac098c1a858c2ce69c3ce6fdac7760b7

```python
    def terminal_value(self, state):
        self._ready(state)
        # The same old units, now two simultaneous outputs:
        # -.25 - .5*MSE_image - .25*MSE_speech.
        return (
            self.nodes["image"][state.image_steps]["terminal"]
            + self.nodes["speech"][state.speech_steps]["terminal"]
        ) / 2

```

## A5.3 setup fee

原成员：joint/composite_costs.py；4332 B / a5e6bd85b13e32e1f488d2f59ddcf2e8c91d02516e87cd1f471dcb0626cefa24

```python
    def setup_cost(self, table_model_macs, planning_gate_calls, backup_calls):
        if any(type(v) is not int or v < 0 for v in
               (table_model_macs, planning_gate_calls, backup_calls)):
            raise ValueError("retained completed work counts")
        fresh_live_encode = sum(MACS[k]["encode"] for k in ("image", "speech"))
        charged_planning_macs = (
            table_model_macs + GATE_DENSE_MACS * planning_gate_calls
            if self.include_planner_charge else 0
        )
        charged_scalar_iterations = (
            SCALAR_ITERATIONS_PER_BACKUP * backup_calls
            if self.include_planner_charge else 0
        )
        amount = ((fresh_live_encode + charged_planning_macs) * self.dense_mac_price
                  + charged_scalar_iterations * self.scalar_iteration_price
                  + self.extra_setup_fee)
        return amount, {
            "fresh_live_encode_macs": fresh_live_encode,
            "table_model_macs_completed": table_model_macs,
            "planning_gate_calls": planning_gate_calls,
            "planning_gate_macs": GATE_DENSE_MACS * planning_gate_calls,
            "declared_backup_calls": backup_calls,
            "declared_scalar_iterations": SCALAR_ITERATIONS_PER_BACKUP * backup_calls,
            "planner_charge_enabled": self.include_planner_charge,
            "external_cost_scope": self.external_cost_scope,
            "complete_physical_cost_established": False,
            "model_backward_cost_measured": False,
            "kernel_walltime_energy_memory_io_cost_measured": False,
            "fee": amount,
        }
```

## A5.3 original profile

原成员：joint/composite_training.py；10670 B / 136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9

```python
PROFILE = Profile(1.0, 0.02, 0.005, 0.1, 4.0, 0.02)
TICK_RATE = -1.0 / 64
MASKS = ((0, 0), (1, 0), (0, 1), (1, 1))


```

## A5.3 setup H consumer

原成员：joint/composite_training.py；10670 B / 136e7790623644ff0c12000c5f61e4b007172d13096d882ad9c29c51b37027b9

```python
    root = visit(CompositeState(0, 0, 2, 2))
    # The scalar count includes this separate one-atom setup backup.
    setup_cost, cost_ledger = costs.setup_cost(
        table.completed_work()["declared_dense_macs"],
        sum(row["gate_evaluated"] for row in law_rows), len(law_rows) + 1
    )
    setup_y = (root - float(setup_cost)).reshape(1)
    result = ndu_backup(
        setup_y, torch.zeros_like(setup_y), setup_y.new_tensor(0.), PROFILE, trace
    )
    table.fence.check(content=True)
    if tuple((id(p), p._version, p.requires_grad) for p in gate.parameters()) != gate_versions:
        raise ValueError("joint gate changed during the same graph")
    return result, {
        "law_rows": law_rows, "state_values": memo, "setup_cost": setup_cost,
        "cost_ledger": cost_ledger,
        "same_event_gate_dense_macs": GATE_DENSE_MACS,
        "fresh_live_encode_and_mask_execution_required": True,
        "H_inverse_interval_proof": False,
        "scalar_kernel": "unchanged e24be0aae02ec02382e52550e06acbc50ba30943",
    }


```

## A6 H expression

原成员：research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_implicit_ndu.py；6473 B / b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f

```python
def _h(u, profile):
    log_cosh = torch.log1p(2.0 * torch.sinh(0.5 * u).square())
    return (1.0 + profile.delta * profile.rho) * u + profile.delta * profile.lam * log_cosh

```

## A6 RHS units

原成员：research/ndu_portfolio_continuation_20261229/natural_inputs/global_ndu_training_round_v1/training_implicit_ndu.py；6473 B / b74950b89cdd5c33861a2c9a80058d53cc1acd85b141270022c54376c145aa7f

```python
            p = torch.softmax(logits, dim=0)
            mean = torch.sum(p * y)
            variance = torch.sum(p * (y - mean).square())
            scale = torch.sqrt(1.0 + variance / profile.delta)
            rhs = mean - profile.beta * profile.delta * (scale - 1.0) + profile.delta * rate
```

## 数学与机器单位

A2沿用原负MSE及两模态平均；它不把Q2原输入改名为target。target范围、有效长度和评分舍入桥另验。

setup_cost 返回 Fraction，调用端显式 float(setup_cost)，随后单原子 ndu_backup 使用零 rate。故在同一声明实数提升中单原子F为identity，根比较是 H^-1(root−fee)；不得把精确tariff、该转换后的word及80步机器值自动等同。

setup 的 planning_gate_calls/backup_calls 随所评策略可能改变；同一个CostContract对象不保证同一总setup。A5.3的S必须包含这些差额及新增selector/观察/验证成本，或证明整笔费用共同。

原_H形式数学上等于 a*u+b*logcosh(u)，实际浮点表达式与实数提升须分开；本稿不从原 residual diagnostic 提升出严格H带。
