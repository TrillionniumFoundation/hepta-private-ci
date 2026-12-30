# GELU 累计预算 runner 与原生回放接口审阅

只读审阅，没有运行真实候选或原生模型。读取的最终源码 SHA-256：

- `run_gelu_protocol.py`：`53f2bcb3b8def26b8de09b425399c14e151125fbc10872fb5ab3c0cfb6b4c776`
- `replay_gelu_candidates.py`：`2a47264f02930377c8f61900529ec5c38135ff9053946663b07f4b4932e04a8a`

## 优化语义

累计归一化坐标 u 映射成 C=Sb·u_body、c=Sh·u_head，Jacobian 同步按尺度变换。内解使用累计新点 v、prior=0、绝对线性目标 target−f+Ju；inactive 坐标始终为零，没有重复计入固定项。组质量按 mass/7 分到候选；lambda 对所有家族保持同一冻结值。

回溯对完整 F64 非线性目标与累计 ridge 重新计算，正确保留 lambda·uᵀstep。raw 余项按质量聚合，没有先居中非负 bounds；body/head 交叉项保留。固定次数回溯、拒绝记录及停因均有输出，不声称全局最优。

协议只声明一个累计归一化 joint 球，没有额外更紧的 block cap。内解使用0.9999安全比例；存储后按原 A1/A3、固定 B1/B3 复算物理差，没有把转存合并 head 后的新球心代替原球心。零步保留旧因子字节。

## 原生图与封存

逐组 [1,7,768] 执行 LayerNorm→完整 base linear+LoRA/index_add→GELU approximate='none'→完整 head linear+LoRA/index_add，固定 CPU Torch、F32 和原组形状；没有执行 encoder。

回放核对输入、协议、source manifest、fit seal、完整12项ID、导出数组集合及参数摘要；由累计 u 重建参数并检查与封存 A1/A3 一致。旧结果不覆盖。必须同时检查 baseline_all_bitwise_equal、候选 finite 状态和实际存储预算；finite+budget 本身不足以证明原图绑定。native/F64 差异单列，未事后选择跨库精度阈值，也没有自动生产采用。

## 已修复的失败记录路径

审阅发现非有限 native 输出原本仍会进入 metrics，使 NaN 到达 allow_nan=False 的最终 JSON 写入，可能丢失完整记录。作者已在逐候选 try 内检查并抛出非有限错误，由 except 记录 replay_failed；baseline 非有限误差用 None 单列。复读确认该修复，不把它称为本审阅已执行的 native 负控。

未发现剩余确定性公式错误。本报告不把作者合成测试计作独立重跑，也不宣称真实12候选或 native 资格已经完成。
