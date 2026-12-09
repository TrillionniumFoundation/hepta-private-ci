# Harmonic NDU 与完整 joint law：有限控制实现

入口说明及自含证明见 `PROOF_AND_IMPLEMENTATION.zh-CN.md`。本目录不修改既有实验或生产入口，也没有执行神经训练。

## 可执行文件

- `harmonic_grid.py`：完整历史树、资源 simplex、路径预算、有限有理 action rows、按 joint law/费用分组的精确 continuation frontier、PSD Gram 检查及全局证书。
- `law_state.py`：向前传播历史分布、期望费用和递归偏好拉回表达式；说明为什么只记录最终边际 law 不够。
- `verify_components.py`：1,875 个完整策略的独立 literal-tree 枚举，339 个 frontier 与向前状态复核。
- `audit_strict410.py`：只读重算原 410 个冻结 32-atom 输出律。完整媒体不变，比较四种已声明的 atom 揭示时点；不拟合、不选择 TEST 输出政策。
- `native_interval_reference.py`：从原 strict410 归档原样复制的 224-bit 有理向外核读者；来源由 `COPIED_SOURCE.json` 绑定，不是本轮新发明。
- `nested_value.py`：真实 prefix branching adapter 的数据读者，返回 fixed-input harmonic value 区间。conditional IID、完整状态克隆及 total bounded kernel 是必须额外满足的执行假设。
- `verify_nested.py`：64 个完整有限创新世界的偏差/覆盖核验及五个分支预算规划表。
- `cluster_risk.py`、`verify_clusters.py`：只使用独立首层 cluster 之间的 PP 项，使同一 prefix tree 可另行估计完整单路径 law 的 proper risk；60 个精确世界比较证明不能把全部相关叶当 IID。

复现时使用一个新的输出目录；已有结果不会覆盖：

```sh
python -B verify_components.py new-component-result
python -B verify_nested.py new-prefix-result
python -B verify_clusters.py new-cluster-result.json
python -B audit_strict410.py /absolute/path/to/strict410 new-strict410-result
```

严格 410 读者需要 NumPy、Pillow 和原归档，其他组件仅使用 Python 标准库。必须用 `-B`，保持封存源目录不增加字节码。原始输入共 69 manifest 文件、9,939,680 字节，全量检查后才计算。

## 已有实际结果

精确有限组件全通过，约束最优逆值为 11824/19433，有限家族 gap=0。新向前分布/偏好表达式对全部 339 条 frontier 重放一致。strict410 的 410 条输入在每一个相邻揭示时点之间都有严格 NDU 顺序，但 joint law 和 MMD 完全相同；这解释目标信息顺序，不是媒体质量收益。prefix 组件仅作有限枚举与预算推导，计 0 神经调用。

当前 3×shared 神经训练的终端样本不能自动识别正 running-income 的逐层 conditional continuation。实际新 prefix driver 将在另外源中明确注册并执行；本目录的 reader 成功也不会把“假定 kernel 在所有创新上有定义”变成一个已证明事实。可选数值拒绝吸收 profile 另见 `NUMERICAL_FAILURE_PROFILE.zh-CN.md`，尚未启用。

未来如复用真实 prefix 媒体评估 proper risk，参见 `PREFIX_CLUSTER_RISK.zh-CN.md`。128 个叶只有 8 个独立首层 cluster；新值估计器排除同 cluster 的 PP 项，不复用原四独立路径梯度公式。

历史组件输出以版本目录保留。最终 `MANIFEST.json` 逐文件绑定当下所有源与结果，`RESULT_INDEX.json` 指明当前源对应的最终结果目录；早期目录仅作为开发期原回执保留，不用其源 hash 冒充最新代码。
