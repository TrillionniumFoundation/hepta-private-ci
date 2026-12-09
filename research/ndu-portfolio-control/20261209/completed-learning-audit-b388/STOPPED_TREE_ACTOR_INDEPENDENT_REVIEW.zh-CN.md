# 随机 STOP 树的独立数学审查

审查者 `/root/ndu_theory`，2026-12-09。只读源码、证明与已生成有理组件；本审查没有修改候选、运行神经模型或产生参数更新。

## 版本

| 文件 | SHA-256 |
|---|---|
| `stopped_tree.py` | `74ea251a840c43d40c8af283c5531dfd38f446a168a3f0502b622b62acbf5261` |
| `components.py` | `c6a2067a4f8d09d29608a76d209362831b739e9df55bf7d9c89d85afc7fe0e94` |
| `PROOF.zh-CN.md` | `a859c3e80a7271363a594eba110d7d65097594792062e91184cb6b04f8717a6c` |
| `COMPONENT_RESULT.json` | `4047e3278f7d40c0786fc039ed8ecdcc5a51586e4301077cf01d26005ce899c3` |

## 结论

未发现阻断其封存为独立纯数学组件的公式或实现错误。结论只覆盖固定最大 horizon、固定合法支持、actor-only 参数变化及冻结生成核的范围。实际神经动态 NDU 控制器仍需要独立 adapter、资格和学习实验。

### 随机 topology 与完整 score

每个实际地址是否存在由其祖先创新决定，因此在本地址动作抽样前已经可测。树概率是实际访问的 actor 与环境概率之积；包含随机 STOP，不包含停止后未访问地址。`enumerate_worlds` 直接对该乘积作三维 dual 导数，`actor_gradient` 对每个实际决策只加一次分数，两者一致的恒等式正是有限随机 topology 下的 likelihood 身份。把祖先分数乘后代输出数量，或删去随机 STOP 分数，都改变真实导数。

合法 baseline 在 event 对应的整个 child 地址处截断递归，连本动作揭示的 successor 状态及 income profile 一起移除。固定替代值 3/4 不读取本动作及其后代；其他 sibling 与本次创新在给定祖先后独立。故其分数期望为零。仅替换 terminal、保留动作决定的 successor income 会违反同一信息条件，当前实现没有这样做。

### 完整输出律与 proper risk

每个活动节点对子分枝的归一化 measure 求均值，terminal 为单位 atom。叶权重为各活动祖先的 `1/n_h` 之积；这保证每棵树质量恰为1，并以条件塔恢复原完整路径 law。STOP child 不再产生分枝或新正收入。

各首层 child 的归一化 measure，在固定根状态/模型下相互独立，且均值相同。因此跨首层 cluster 的非对角 PP 项与完整 Q 的线性 PQ 项给出原 proper risk 的无偏估计。组件直接验证其期望等于两 atom 原 law 的风险。不能把 cluster 内的相关叶子展开成 IID U-statistic。

随机 STOP 的拓扑与动作/状态相关，所以平权所有终端叶一般会 length-bias；组件明确给出反例。这不等于所有随机 shape 都有这种一阶偏差：固定深度、完整 shape 在模型运行前独立抽取的 positive RR 特殊 profile 中，各叶边际仍同原 law，均权测度一阶期望可以正确，尽管它们仍不是 IID。

### Jensen 包络

root child 的范围并入立即 STOP 的原 terminal inverse，不能只用继续节点变换后的范围。实现将两者取并包；`L=β/(im+β)^2` 与负二阶导数一半 `A=iβ/(im+β)^3` 的上界位置正确。后继向下偏差取统一最大值，再加 `A·range²/(4n)`，得到合法单侧值界。状态相关但抽样前已知的 income 不破坏逐状态证明；若收入改由当前未揭示动作选择，则需更改偏好时序，不能继续把它移出原条件均值。

### 证据含义

已生成组件对3个policy点各枚举1156个完整有理世界，合计3468个，独立比较概率 dual 导数与两种 score 形式，并保留全部18项负对照。每条完整路径预算与实际树的共享前缀计算成本分开记录。该证据验证有限组件及其具体接线；不认证真实 Hepta 的全域 totality、一般连续核微分交换、总体 NDU 梯度等于 finite-tree 梯度、未知输入泛化或训练获益。

本审查可支持将当前版本封存为纯理论/组件依赖。若后续修改动作信息、随机 STOP 时序、分枝数、目标或数值核，需对实际差异补记。
