# B2 离散概率律连接：已采纳更正

本附注与原 `b2_discrete_gaussian_law_bridge_v1/THEORY_ZH.md`、`INTERFACE_DESIGN_ZH.md` 配套阅读。原十件及原索引保持原字，独立审阅原件位于 `b2_discrete_gaussian_law_bridge_peer_v1/`。

## 1. Entropic 层的温度定义域

原理论 §3.4 的全部 entropic 定义、Jensen 比较和式 (3.10) 明确限定 **tau>0**。tau=0 没有该表达式；tau<0 不满足所述 `0<=Q-E_tau`。这里使用“单调、平移等变、1-Lipschitz”描述该算子，不把“正核”误写为效用值必为正。

## 2. 有限时域与 action-CE 的接口指向

原理论 §9 和接口表中“C03 Action.epsilon”修正为：

- **F01** `Action.epsilon` 接收已经完成 inverse 的 value 层局部误差；
- **C03** 的实际接口是 `action_errors(local_errors=...)`，合成后继误差后交 `node_envelope` 的两组五动作误差；另外提供 `uniform_envelope`。

两条路径均只对 score 层误差施加一次 cubic inverse 系数。value 层误差和后置费用不重复衰减。

## 3. 采用范围

独立全文审阅支持中央同支持 inf–sup 恒等式、47/120 与17/120条件余量、pre-/post-fee域命题、W2常数和时钟／尺度关系。上述两项文档更正现已采纳；没有改动原实验、价格、目标或程序。原理论不因此成为生产IEEE误差或端到端收益证明。

原理论 SHA256：`fccc80fd78d21abbb223e3c0be47037c3c69ca3f0e1f85eca1876ed3d6e57548`。

独立审阅 SHA256：`c19cb236dd2861f7960bfec97827898f1388aaf26c307b36b3eb3e47815a7fe6`。

建议差分 SHA256：`c2590bb9a167a9e248a13072a272e4b47c132597d066fc2ee69637a19c852ed3`。该差分保持为原始建议，不在封存文件上覆写。
