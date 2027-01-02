# 原始 Stem 谱编辑：首轮有限资格结果

## 已执行结果

冻结候选 `d1a19bfde0905a9d676c8b80e9da3fea8da93f6d` 的唯一 create-only attempt1 返回 0。
60 组父子输入对调用原始 `Stem.step` 120 次，四条碰撞历史再调用 8 次；合计开始和完成均为 128 次。
408 项诊断检查全部通过，失败检查 0，异常 0，没有重跑。资格器内部耗时 1.67258378599945 秒。
执行 Python 3.12.16、NumPy 2.3.5、SciPy 1.17.0，x86_64 little-endian。

原始 13 份运行依赖来自 `5db032e2308b1904bcbb4a3d7dff91daf459a08b`，前后逐文件字节数、SHA-256、Git blob 相同。
资格器、协议与源锁也前后不变；外部 freeze 为 `9ed6a11efe228ed1863e9b80950688596dd1e064eb686ef1f3a0bb822c2de087`。
当前模型源码 SHA-256 为 `886f48b9295c16763c3c0e8caa8dd3df5caf86171bf16a3cfc2c595787d9f9b1`；没有借用旧版本的 50 次前向资格。

## 面板实际覆盖

| 预先冻结的 profile | 输入对 | 最大 mode 差 | 最大 mean 差 | 最大输出差 | 最大输出上界 |
|---|---:|---:|---:|---:|---:|
| unchanged | 12 | 0 | 0 | 0 | 0 |
| rates_up | 12 | 0.05191247495837492 | 0.01926955670749242 | 0.03853911341498484 | 0.07144725870092188 |
| rates_down | 12 | 0.05150788475867307 | 0.01962036295499281 | 0.03924072590998562 | 0.07274797075670568 |
| mix_reverse | 12 | 0 | 0 | 0 | 0 |
| rate_mix_residual | 12 | 0.05191247495837492 | 0.019269556707387725 | 0.03853911341477545 | 0.07144725870137662 |

这些列是各自跨该 profile 的最大值，并不声称最大误差与最大上界必在同一输入出现；逐输入检查和完整数组保存在 TRACE。
实际 smoke 构造的混合权重均匀，因此 mix_reverse 是零改动控制，模型身份也未变化；它没有覆盖非平凡的混合权重重分配。
组合项预先指定末权重增加 `2^-42`，实际系数差之和与 L1 均为 `1/4398046511104`。
这个残差小于预先冻结的 `5e-12` 绝对诊断容差，因此不能据本面板声称实测区分了保留或删除残差项的必要性。
理论中的残差项仍由确切实存系数的代数推导支持；本次没有按结果更换 profile 或容差。

所有相同 core 的成对调用中，boundary、ready、非 memory 特征保持字节相同。
mode、mixture、全部 28 个输出的界及任意时长的指数差包络，在这些预先冻结输入上通过普通 F64 诊断。
零外部 elapsed 保持原 memory 字节不变；unchanged 完整状态与输出精确相同。
这不是外向舍入证明，不是全状态域认证，也不是任意未来轨迹的保持资格。

## 完整状态碰撞与迁移拒绝

实际原始 width=4、layers=1 Stem，父模型 core 全零后仅设置 input_projection[0,0] 和 out[0,0] 为 1。
子模型唯一 core 编辑是 `blocks.0.time.weight[0,0]: 0 -> 1`；readout、谱和混合权重保持不变。
H0=(0,0) 与 H1=(e0,0) 的父模型最终完整 State 元数据和全部数组字节相同，最后输出和特征也相同。
相同两条历史的子模型 ready[0,0] 相差 `0.023064947629049093`，所有终态 cursor=2、physical_time=2。
这给出本次固定 core 编辑下仅凭父最终状态无法恢复两条子历史结果的真实反例。
调用原始 `child.validate_state(parent_state)` 实际拒绝，错误为 `state core/encoder/clock/runtime identity mismatch`。
独立 Fraction 对照同时得到旧衰减 1/2 时两历史均为 3/16，新衰减 1/4 时为 7/128 与 13/128。
Fraction 计算与解析峰值公式不计为原始模型 forward。

本次没有调用 Owner、原生 HIA、GPU 或应用，不授予新的状态迁移/设备执行权限。
已有 retained-history replay 路径需要另按其原合同采用；本结果不替代 Owner 资格。

## 原始证据

`evidence_attempt1.tar.gz` 包含 16 个原始文件：全部 8 份实际模型 NPZ、完整 TRACE、完整 RESULT、前后源快照、原始 stdout/stderr、命令与执行回执。
归档 518280 字节，SHA-256 `7780b814afb885ebf7eb9e8c5ecd8ec198f540bb2b6fe142057a7d1d42f6bb38`。
原 RESULT 38339 字节，SHA-256 `59ebe6e684dc42c94c16fee9dd4ac2233bc7427e204032c2851e1b7fcbb3e67b`。
原 TRACE 3129444 字节，SHA-256 `6f53d0dbb63b3f4b94bb533ec601492ab902ad8c8743cf73ec193aaac8dff252`。
`RESULT_VIEW.json` 是完整 RESULT 的紧凑 JSON 语义副本；原始字节仍在归档，MANIFEST 记录每个原件的身份。
