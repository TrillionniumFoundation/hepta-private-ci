# 递归 NDU 整树训练：新独立数学候选

完整证明与限制在 `PROOF.zh-CN.md`。`tree_objective.py` 提供普通标量 tensor 所需的 harmonic 树、一阶 whole-tree score surrogate、合法 baseline 接口及可选整树 Gaussian proxy。真实 Hepta adapter 必须独立保图并提供正确的 factor；本目录不运行或修改模型。

`error_bounds.py` 给出 value bias 的有理界和附加统一 Hessian 条件下的 gradient gap。`exact_components.py` 与 `gaussian_component.py` 已实际复算有限条件模型和非可加 Gaussian identity，结果在 `COMPONENT_RESULT.json`。计数0条神经路径、0次优化器更新。

用 `python exact_components.py` 复算。已有 law-grid/prefix-reader、Neural prefix 或其他已冻结训练源均未修改。

## 实际三种估计器的建议调用配置

* **raw**：所有 baseline 设为0，不传 GaussianProxy。
* **centered**：core-H、text、raw-media 各使用合法的整子树替换 baseline，不传 GaussianProxy。
* **whole-tree Gaussian CV**：core-H/text 保持合法替换 baseline；raw-media 的 baseline 设为0，再传同数值函数的 fixed/transported 整树 proxy。媒体权重因此是 Froot−Croot。

三种估计器不需要相同 baseline。API 数学上允许任意合法 baseline，但若 C≈F 且旧 B≈F，再使用 F−B−C，可能人为放大媒体 score 噪声。因此推荐的 CV 配置不把原根值 baseline 叠加到媒体 proxy 上。

注册实际 native 根值应保留真实交付目标的 double primal；固定 payoff 时作为 detached 数值进入 score surrogate。fixed 与 transported proxy 必须有相同 forward bits，其区别只在 Gaussian transport 计算图。三个 estimator 的梯度不要求逐样本相同。
