# HCSN：两个已保存 KKT 点到有限 F32 路径

本包是新的源码实现，执行身份为 `wsp-bd719729-primary12-hcsn-fixed-kkt-f32-path-v1`。当前没有执行目标函数、Fraction 运算、RNE、候选构造、模型、消费者、H 作业或任何固定病例。仅允许 Root 在独立源码审查、真实 metadata 与最终准入都绑定后派发一次。

起点为原已存 HCSN current 字段，不是重新选择的预算母锚。预算始终是原 zero-posterior parent 的加权 L1 总成本不超过 4，原 old24 两行合计 48 个物理字完全固定。两个目标按原 journal 中 L1、L2 的固定顺序读取，不重跑 solver、proposer、原 20/42 病例或从 TRAIN 重建保护域。

每个目标按 tau=1,1/2,...,2^-62 检查 63 个点；最后一个槽是 tau=0 的完整原字回退。正步长在 half-value 空间精确内插，使用原定义逐字提取的 finite nonnegative F32 nearest-even 函数。每次都检查全部 379 个已保存约束，返回第一个通过点，包括尚未改变物理字的通过点。没有通过质量指标决定 tau，也不在两个目标间择优。

379 行由 12 个非负约束、1 个原母锚预算、354 个原 TRAIN 保护行、12 个原有限表示上界组成。有限上界仍是保存的有效系数上界 `(2^24-1)*2^105`，不扩大到其两倍。选中字段经另一套物理 F32 解码、逆序精确点积与全部 379 行复核；只生成新隔离文件，不回写模型或服务。

## 完成资格

`source/outer_once.py` 是唯一入口，先用 `--mode metadata` 做字节/运行时观察，再由 Root 另给最终 admission，使用 `--mode science`。两个阶段各有独立 create-only 输出目录。源码/六个固定输入/当前实际加载的 Python 文件和映射库需前后相等；这不是完整 OS、动态调度或 CPU 数学后端证明。

Root 必须在实际入口之外落实 55 秒 TERM 和最多 1 秒 KILL 清理界；内部 50 秒工作截止与 52/56 秒 CPython alarm 不是独立 OS watchdog。成功必须同时有真实子进程 exit0、WNOWAIT 保留 leader 时清理 PGID 后直接 reap、最终日志上限、完整 manifest、原字归档和实际 outer exit0。任何中断、超限、身份变化或失败都保留，不能自动重试。

## 资源与输出

总 CPU 40/42 秒拆为 parent 1/2 与 child 39/40；总 AS 512 MiB 拆为 parent 128 与 child 384 MiB，二者使用同一个 CPU。这个分配比原单 worker 上限更严格，不扩大资源。完整每阶段证据的成功上限为 3 MiB，包含实际目录、outer 日志、archive 和 archive receipt；单文件最多 2 MiB。若保存完整 archive 会超限，流程失败而保留已写原件，不能删除证据让它通过。

每次完成候选保存 379 行通过 bitset、失败行索引及精确 slack 序列哈希。失败行名称由同包 `DOMAIN_LAYOUT.private.json` 的固定映射完整恢复，不在每一条 journal 重复长名称。选中两字段另保存完整 379 行 exact slacks、384 字节 payload、NPY/NPZ 和各自状态。

结果最多证明固定有限路径选中了可存储且满足所检查约束的点。不能把连续 KKT 最优变成离散全域最优，也不能称 Brier、分类、ACT、金融收益或 NDU 已改善。L2 原目标 `objective_value` 是物理 posterior 加权 L2 平方的一半；本包不重算该目标。

原计划 tree `fa463b611e69169481b6f92550d11966ccec5df9` 保持不变。本次复用了该计划的固定两目标、完整域、顺序和边界，只补实现、控制与明确计账。运行前请读 `PROTOCOL.json`、`BIT_BOUNDS_ZH.md`、`RESOURCE_SCOPE.md`、`SOURCE_PROVENANCE.json`。
