# A4 固定七臂、两代研究控制器：源码冻结合同

本目录是实际科学调用链的静态候选，不是已完成的 56 单元研究。A2 V9 的人工资格已独立通过；A4 原 20 个边界案例和新增 2 个费用案例分别只运行过一次，均无模型、原生或正式数据调用。它们验证记录绑定和费用分支，不证明七臂科学收益。

## 实际进程与原件

入口是 source/study_entry.py。一个 HeptaRuntime durable job 直接启动一个 Python controller，按固定 7 臂 × 8 seed 顺序完成两代，随后同一 controller 执行唯一 E 批次。不会额外 Popen 一个 unit-controller。A2 和每次 HIA 调用是这个 controller 管理的单次子进程；等待原子进程真实结束或保守记录 UNKNOWN，不用新 operation 替代未决工作。

runtime_owner.py 从当前原 h job 的 request、started、owner-intent、child、launch 和固定 runner.py 读取身份，并逐次核对 supervisor/controller 的 PID、PPID、boot、start ticks、namespace 和 cgroup。只允许这两个原拥有进程在阶段边界存活；不是删除独占条件。runtime_measure.py 对整个 cgroup 计时/计 CPU，包含 supervisor，物理写入未知保持 null，内存 peak 明示 TREE_PEAK_UPPER_BOUND。

## 输入、方法与消费

共享 T1 normalizer、六份 encoding 摘要、逻辑 cell ID、16×12 形状、causal/multimodal、每行 160000 微秒时间坐标均固定。seed 只改变原冻结 schedule 生成的初始 Q/K/V/L 数字。head JSON 不带 scope 或 generation；第二代读取实际 accepted owner 中的完整 head payload 原字节，不重新序列化。

训练 A2 输入只含原固定 16 窗和完整 head，Rust 不接收标签。V/next-use/E chunk 最多 64 窗，走实际 R1 三组件 owner/CURRENT、原 Reader、真实 Sparse commit、普通 Agentd 消费；独立 scorer 的固定 Q/2 决策门不根据标签反写 expected action。参数 identity 同时保留完整 JSON SHA、49 个 i64 数值 SHA、24 个 Q/K SHA 和实际解码 semantic SHA，互不替代。

generation_optimizer.py 接已付费的真实 parent A2 原件。三个局部信用臂固定 64 批，每批 16 eligibility 与 1 update；reverse_mode 固定 64 批和原 AD；two_sided 固定 32 批、原方向、两次实际 16 窗 Reader；box_lsq 固定 256 eligibility 和原 BVLS，无训练 Reader。frozen 不训练。沿原记录保留全部中间参数来说明固定轨迹，不进行中间筛选。每代唯一完整 candidate 的实际 V 评分才进入原 exact_metrics/chain 规则。

## 费用的三个层次

1. unit gross 从每次原 envelope before 到最后科学核验、留存及 END 写入后的新采样；包括入口装配、host optimizer、所有原 A2/HIA 调用、解析、验证与日志。phase 记录用于原件归因；gross 不与 phase 再相加。
2. 单元之间和共享准备属于 shared science，不算成等待单元自己的 active 时间。所有已知 prior shared 原始费用和本次 shared 区间以固定 56 为分母。最终必检 56*unit_gross_ns + shared_total_ns <= 56*1200e9；准入按 shared_total/56 向上取整扣剩余额，E release 前重新检查，最终使用完整 shared 总额。
3. 最后科学结果、账本核对和科学留存先完成，再做最终 shared sample。随后仅有限 measurement 报告和原 h terminal。最后至多 8192B terminal 写入不冒称自行精确计量；独立 h 原终态记录其外层工程尾部。没有递归自计量或硬实时 fsync 声称。

失败 prefix 归实际 unit 并推进 last，不再次归成零模型 shared。任一次非静止采样永久标记 UNKNOWN，即使后来子进程消失也不能恢复新准入。phase projection 抛错仍保存原 reservation/BEGIN，按原上界记 UNKNOWN；冷热重开均拒绝丢失/替换它。

prior_shared_cost_projection 必须逐条链接已存在原 receipt，标清 duration 的原字段、时钟和覆盖范围。无法从原件证明的费用不填零，不能仅靠 schema 获得 COMPLETE。具体可执行输入清单仍须绑定这些已核原件；本源码冻结不代替该准入。

## E、资格与执行范围

curator_catalog.py 只可由另行批准的独立 curator 入口导出 V1/V2/E 的 ID/哈希目录；它会读取标签，故禁止在 learner 中运行，也不继承 A4 study GO。learner 在 112 个原两代终态或明确失败前不打开 E 特征/标签；E 只解封一次，三个 head slot 各自进行新实际调用。

原 20 资格的固定输入和完整原件在 boundary-exec-v4 与 boundary-result-v4；新增两例在 gross-exec-v1 与 gross-result-v1。两次实际 job 分别 1a2a5a0a460-d253-17252、1a2a5a4cf31-d253-172bd。两组生产模块的逐字来源可由各自 source manifest 与本清单比较；本目录旧 helper 只有保留差分的空行压缩，不构成新资格执行。

正式研究尚需 root 对最终 source manifest、精确 input pins、实际 host/dependency admission、原 prior 费用、独立 curator catalog 和唯一 study GO 完成审阅。本目录无自行训练、自动重试、替换 seed 或提升资源门的入口。
