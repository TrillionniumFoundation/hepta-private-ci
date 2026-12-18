# 三节点策略核心静态复核

审阅者 event_control。全文读取以下八文件，仅做数学/源码与 AST/hash 核对；没有导入模块、计算 q、拟合、读新8数据或调用模型。

| 文件 | Git blob |
|---|---|
| policy_math.py | 1aa4894f362f4e540bc4c3910220f5666e516f56 |
| observables.py | 7ef2deb93ad4e93a32ddc935e2d8c477a2d4ead6 |
| policy.py | facf239fc59e6571bdc9bc1ed20e81870ec4cb17 |
| fit_heads.py | 45b1298433a2213cf59f4a8620c2fcf48d30bc40 |
| development_data.py | e495b37c85c7b1becb5881682b05cd3a3faa3e9c |
| development_quality.py | dd4e163c60a9e71d513143130b8a18ab2d0e11a6 |
| DESIGN_ZH.md | 823589c1fc03a4440a3ed8cc4ef1ba371e6c1e5d |
| PROTOCOL.json | e0e88547f20ac0bf30e39c7e049c43ff5b38e245 |

## 结论

在固定 k0/k1/k7、horizon3/2/1、root budget2/4/16 的已声明范围内，未发现阻断性的数学或核心接线问题。该结论不替代后续实际旧数据加载、独立数值读者与盲测封存。

clock 的 D 与 r 满足实数半群关系；continuation_target 的 g_eta(r)+D exp(-eta r)g_(eta D)(child_return) 正确保留全局风险时钟。k1 标签的未来费用为2或14，不重复 root2。冻结 head1 后在 eta_root D2 下选同 cohort 的真实旧终端反事实构造 root full 标签，未用预测分数替代回报。短/满预算只路由同一 continue 的不同可行续值，B16没有额外 short 动作参与竞争；精确并列 FINISH。全部费用仍按物理整数扣除。

R范围[-1/16,1]和eta[0,2]保证真实U落在投影区间内。Fraction向下cap和非有限拒绝保持指数矩正性。真实条件误差确实若在全可达域受控，则两层损失上界2epsilon0+2G2epsilon1成立，G2不能默认至多1；CE变换导数可用exp(2)<8控制。设计明确本实验尚无这些条件law的统一误差证据，旧残差不替代新内容统计保证。

12维固定特征只读当前accepted state、context和原noise；k0的matched/shifted能量alias真实存在且已承认。两次augmented lstsq对应五头，P为0/1对角阵，normal residual中的P等于P^T P；无超参搜索。同开发数据选child再拟合root可能乐观，已如实声明。

development_data 对RESULT使用正确的flat state_sha256，完整metadata来自NPZ，未重复continuation旧schema误读。此处只审loader代码，未声称重新执行六文件加载或独立重算旧质量。质量先逐图固定alpha组合再整批平均，随后对完整cohort回报施加g/CE，风险点复制不增加独立内容样本量。

核心 decide 的remaining输入本身不是预算authority；最终接线必须由真实owner，或明确标为离线snapshot的受控数据提供。设计对此已区分。624实际反事实采集费用与离线选中2/4/16路径费用分开报告，不能退款或冒称实际在线节省。全停0和不利结果保留，不做性能预设。

审阅未覆盖尚未冻结的执行包装、训练结果、盲测decision封存和独立数值读者，未作新的科学执行。
