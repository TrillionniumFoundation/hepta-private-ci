# C 组：固定 222 次真实路径 worker

SOURCE ONLY，未导入、解数组、采样或模型执行。A/B 已封存原字节不变。`run_selected.py` 必须由后继标准库 driver 在完整来源、实际发布收据与运行时门之后导入；它本身不是裸执行入口。

计划完全沿 A：三 seed，baseline 五定向见证→32 自然路径，再 edited 同顺序；共 222。模型用 CPU float64、Torch 2.14.0+cpu/NumPy 2.3.5，Torch 内/间线程均设 1。set_arm/恢复明确在 torch.no_grad 中，实际路径另进入 inference_mode；没有 optimizer/critic/full tree 调用。

每 arm 之前核未编辑参数和所有 buffer；arm finally 核路径未改变该 arm；seed finally 恢复原 baseline 并核全部身份。异常时记录已开始 attempt、其原始异常与恢复实际观察。Worker result 的 failures 保留 Python exception chain；不得从恢复成功倒推原 attempt 通过。

三个 seed 的所有 222 路径结束后才解 target 和旧保存批次；导出批次不持有策略对象、不进入 run_path。自然 192 与定向 30 分列 12 组；输出 96 对单轨迹 realization 的 quality/reward/MAC/pixel_error 差和全部负数。MAC 差为负代表花费较少，不能把所有负号统称性能失败。

一次 Torch CPU RNG state 首末相等检查限定在科学 imports 之后、模型加载到全部路径之后；初始化可能有其内部行为，不声称整个进程无内部 RNG。实际采样只由 A 中显式 PCG64 提供，原 raw64 上限 768。

PATHS 与 COMPARISONS 各直接写 gzip：每条最多 1MiB，原始 UTF-8 流各最多 32MiB；任何 write/flush/fsync/close 错误永久锁存，首失败停止后继路径。单 JSON 2MiB、交付数组原始 bytes 1MiB 界。这里是应用层返回后/写入前大小门，不是 OS 对内部临时分配的硬上限。

最后保存 LAST_ATTEMPT、LAST_COMPARISON、MODEL_IDENTITIES、DECODE_EVENTS 和实际返回图像（可为空或部分）；完整或失败都保留这些现有证据。gzip footer/最终 JSON 失败可导致实际 child 非零，外层不得只看此前 result.passed。最终完整性仍需实际 child/outer/原 H 终态及文件 manifest。

run_path/attempt 的计时不含后继 JSON 编码、gzip/fsync、目标/旧树审计。worker 总时段覆盖这些开销，另保存 NPZ 解码事件和返回后审计段；与各路径段相互包含，不能直接相加声称总时长。本轮不是配置调参或墙钟性能比较。

成功须实际 222 完成、222 比较、14 NPZ 解码、30 见证总 MAC 335616，以及各原计划硬上界。planned 不填 observed。过早失败不会为了凑计数补跑；旧 posthoc 收益不因此升级为新 holdout 或四模态结论。
