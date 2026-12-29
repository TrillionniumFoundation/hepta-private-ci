# 可直接接合共享 encoder 的接口

生产扩展文件：source/alpha_binding.py、source/alpha_state_vjp.py。依赖原 multi-target Profile（目录名 multitarget_control）；不依赖 Torch、NumPy 或 SciPy。资格程序单独使用原独立 SciPy/NumPy reference。

    from alpha_state_vjp import augment_solve
    report = augment_solve(profile, original_solution,
                           forward_id="seed/arm/step/context", cotangent=1.0)

original_solution 是原 solve 的完整返回，不是分离的 detached public prediction。函数只取 original_solution.final；验证 solve/profile/final_gate，不调用 full/root/reduced/solve。original_solution 的 failed/IterationLimit/unaccepted 状态直接拒绝。另有 augment_full(profile, original_full_result, forward_id=..., cotangent=...)，只用于固定控制点的资格和显式研究调用；不声称优化完成。

返回主要字段：

| 字段 | 形状/含义 |
|---|---|
| value | 原保存值的原数值 |
| gradient | 原控制梯度，5 x 4，顺序 x,y1,y2,y3,y4 |
| gradient_flat | 同梯度按上述行优先展平 20 项 |
| initial_gradient | 四个原 z 偏导字，核过 gx+d/H'，不减 carry |
| alpha_gradient | 四个包含归一化分母项的同点 alpha 偏导 |
| omitted_denominator_alpha_gradient | 故意错误的分母遗漏消融，单列名称与范围 |
| seeded.initial / seeded.alpha | 显式 cotangent 乘单位偏导 |
| seeded.omitted_denominator_alpha | 同一错误消融的上游种子版本 |
| same_forward | 原 q、完整 8 原子、p、F_e、各层 root/slope、h/h_s、绝对状态的副本 |
| binding / binding_sha256 | Profile + caller label + 原点固定字段的规范 JSON 内容绑定 |
| accepted_saved_root_residuals | 五个原 residual 的观察验收，非严格误差区间 |
| counts | 四 normalization expm1、20 曲线偏导；新增 full/root/solve/F/B 均为 0 |

单次 augmentation 仍做 shape/有限性/精确 dyadic 可行性、内容 hash、复制和代数 joins；不能将这些成本称为零。没有新的原生 EpisodeCounter 责任转移。

共享 encoder 的固定训练菜单可使用 136 次原 solve.final -> 136 次 augmentation，不增加一次 full 或 root。对 batch 平均请显式用 1/B 的 cotangent，或在共享 Torch 图累计单位偏导后由训练器统一缩放；只能采用其中一种，不能重复缩放。

Native bridge 可直接绑定 same_forward 中的 node 记录：末层 rhs=late_rhs[j]、value=late[j]、root=late_roots[j]、slope=late_slopes[j]；根 rhs=root_rhs、value=value、root=outer_root、slope=outer_slope。Profile 提供 dt/discount/utility_curvature/risk_weight/law，point 提供 atoms/risk_scale/risk_partials。binding.point 包含全部这些字段。先 residual 门再 slope/division 的顺序在本接口中固定。训练参数/随机种子/上游 Torch 图真实性不是这些数值字段自身能认证的内容，必须由实际训练 owner 另外绑定。

原 solve 来源 bundle 766a6488a0e6fec82a02c8eaf64cdf1cd6981284；原 11 件源逐字纳入本包，只增加四个顶层模块，没有覆盖原 Profile、solver、参考或资格菜单。Root 报告原 12 AFW 实际已通过；本作者未另行执行或重收该结果。新接口及其 15-case 资格尚未执行。
