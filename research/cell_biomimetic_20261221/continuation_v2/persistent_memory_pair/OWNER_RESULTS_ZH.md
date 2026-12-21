# 两个 HIA 持久寄存器由原研究 CellOwner 原子提交：实际资格结果

本轮已把公平预算实验的 `first/latest` 两个记忆槽接到**两个独立的 width=1 HIA kernel checkpoint、同一个原研究 SQLite CellOwner**。固定源码进行了一次四进程执行；完整输入、真实 native 返回、原始 SQLite、阶段日志和独立只读核验均已封存。结果闭合了本切片的数值执行与研究 owner 生命周期连接，不代表分布式多 owner 原子提交、Rust owner 接入、生产采用或 RSI。

## 1. 冻结输入与执行身份

| 项目 | 固定身份 |
|---|---|
| 资格源码 | 112 份，`SOURCE_FREEZE.json` SHA256 `945101b98b5c5e85db1e2d1388ec39e81bf9d9cce7311fb06c326bf756a4b7ee` |
| 原数值源码 | 另外 9 份，逐份与上述冻结清单匹配；本轮未重编译 |
| 原 HIA 库 | 33,576 B；SHA256 `22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8` |
| 科学输入 | 原公平预算研究的 40 个文件；pin SHA256 `ada78d5dca45b399832572adab2a0db855646f8c6d750a54e5264ecc44792a06` |
| 实际源码 manifest | SHA256 `a859be87c005c2114b14e356db353c5a8fe8906f6f2b312295554c755378cc71` |
| 源码发布 | root 已报告推送到 `12d54f7920e56e69c49236015ca9cca09b806958`；本报告独立验证的是源文件字节，不以该发布消息代替字节核验 |
| 实际运行 job | ROG `1a2997b616d-d253-480a`；稳定 key `hepta-pair-8250-four-phase-owner-v1` |
| 外层进程状态 | 实际查询 `succeeded`、exit `0`、日志完整；没有自动重试资格阶段 |

准确 argv、原调用和实际进程状态分别保存在 [RUN_RESULT.json](execution_owner_v1/RUN_RESULT.json)、[OUTER_EXECUTION.json](execution_owner_v1/OUTER_EXECUTION.json)、[TERMINAL_STATUS.json](execution_owner_v1/TERMINAL_STATUS.json)。原库此前的 173 次数值调用与 34 次拒绝零写结果只是复用资格前提，本轮未重跑该数值套件，也未把它并入本轮调用总数。

## 2. 四个真实进程及账本结果

| 阶段 | PID | 实际退出码 | 本阶段 HIA 调用 | 主要观察 |
|---|---:|---:|---:|---|
| live | 2802976 | 0 | 2309 | 4096 个原始输入宏事件，加两个生命周期基线；旧请求重放零调用，已知错误在 native 前拒绝 |
| cold | 2803016 | 0 | 4 | 独立进程恢复同一 DB；33 条既有 receipt 重放零调用；两次双槽 READ；显式 restore 后旧 owner epoch 拒绝 |
| pending-kill | 2803048 | 79，预期注入 | 4 | 真实执行到 latest RESET 返回，尚未执行 latest WRITE；随后 `os._exit(79)` |
| pending-cold | 2803080 | 0 | 0 | 原 pair 未部分提交；同请求、新请求、checkpoint、未知 readback 四条路径均拒绝自动继续 |

四个 PID 均来自阶段原件，退出码来自原驱动记录。最终原 DB 的只读 SQL 核对结果是：

- 4106 条 committed intent，其中 4102 条接受、4 条已知预检查拒绝。
- committed receipt 计入 2313 次真实 native 调用；另有 4 次已返回但未提交的 pending 调用。合计本轮实际观察到 2317 次 HIA 调用。
- 已提交逻辑 work 为 8732；中断请求完整保留 16 单位预留，没有退还、部分结算或重执行。
- 仅 1 条 pending intent，其 receipt 仍为空；当前持久 pair 与中断前保存的完整旧 pair 相同，owner sequence 未推进。
- 40 个实际 cell partition、41 条历史 epoch、77 个 checkpoint；其他六个职责的占位组件调用数为 0。
- 主 `owner.sqlite` 与关闭后的最终 snapshot 逐字节相同，均为 13,385,728 B，SHA256 `e915f0cbddbfad893ded349153157f8d0a724de803f80b28edcab24d0778e3a9`。

原研究 owner 的现有 admission/intent/settlement 规则保持不变。宏事件的全部命令与预算先校验，最多 7 次 native 调用的 proposal 只有在原 owner 一次 settlement 中才成为持久 pair。中断记录只用于证据检查，没有被用作可信 readback 来绕过 pending。详细账本见 [INDEPENDENT_SQLITE_SUMMARY.json](execution_owner_v1/INDEPENDENT_SQLITE_SUMMARY.json) 和 [INDEPENDENT_CHECK.json](execution_owner_v1/INDEPENDENT_CHECK.json)。

## 3. 与公平实验原始 cue 的精确对应

本切片读取 8 个原训练 seed 的 4 个调度 family，各取原测试数据的第一条 128 事件序列，共 32 条流、4096 个宏事件。输入的原 int16 cue 按 `code / 2048` 对应到 Q24 整数 `code × 8192`，不改变源数据、门控或捕获位置。原数据文件含更多序列，本次没有声称全部序列均走过 HIA。

每个宏事件都同时检查：原输入事件、独立整数规范产生的 checkpoint 和 READ 值、实际 HIA 输出、原 SQLite receipt 与持久 state。first 保留最近 global RESET 之后的首个写入，latest 每次写入执行 RESET→WRITE；未要求 READ 的事件没有免费 native READ。捕获位置为 8/16/32/64/128，合计 160 个事件、每个事件读取两个槽。

实际科学段调用数为：

\[
2\times244\;\text{global resets}
+227\;\text{first writes}
+2\times628\;\text{latest writes}
+2\times160\;\text{captures}
=2291.
\]

| 每宏事件调用数 | 0 | 2 | 3 | 4 | 5 | 7 |
|---|---:|---:|---:|---:|---:|---:|
| 宏事件数量 | 3156 | 697 | 155 | 16 | 68 | 4 |

零调用宏仍经过真实 owner 入账与完整 pair 状态绑定，不等于零总成本。本轮没有训练、重新拟合 readout、挑选新结果或重算原科学成绩；它验证的是已冻结数据子集上 Python 参考记忆特征对应的 HIA/owner 执行。原 fair-budget 的 NMSE 结论不能改称已全面由本库在线产生。

## 4. 成本与内存口径

科学段 4096 宏事件的原测量累加如下；均为此次单次运行记录，不是经过重复测量的性能比较：

| 项目 | 实测总量 |
|---|---:|
| native 函数计时 | 5,139,577 ns，约 5.140 ms |
| 组件调用计时 | 567,688,748 ns，约 567.689 ms |
| owner 框架时间，roundtrip 减组件计时 | 1,048,819,509 ns，约 1048.820 ms |
| owner roundtrip | 1,616,508,257 ns，约 1616.508 ms |
| 额外只读状态 inspection | 441,254,182 ns，约 441.254 ms |
| 科学段逻辑 work | 8678 |
| 全驱动 wall，包括四阶段及其 checker | 3,565,362,684 ns，约 3.565 s |

组件计时含 host 校验、缓冲区和输出处理，native 计时是其中一个子项；inspection 在 owner roundtrip 之外。进程 startup、源文件/输入检查、日志输出及原只读 checker 另有成本，不能把 5.140 ms 当作整个组件耗时。pending-kill 未保存 native 纳秒计时，本报告不补算该缺失值。

| 空间或序列化量 | 观察范围或固定量 | 范围说明 |
|---|---:|---|
| 两个 kernel checkpoint 的数值 frame | 2 × 68 = 136 B | 不含任何 owner/组件元数据 |
| 同时活跃 native ABI 载荷 | 有调用时 224 B | 一次 source 68 + output 88 + command 68；两 kernel 顺序调用 |
| 同时活跃 ctypes buffers | 有调用时 323 B | 包括实际 guard/分配字节；不是 Python 总堆 |
| 预先规划的 command 字节 | 0–476 B | 最多 7 × 68 B；生命周期层还保留其他对象 |
| 输入 canonical JSON | 264–271 B | 每宏事件 |
| 持久 pair state canonical JSON | 612–629 B | 包括身份、cell/run、宏序号及两个 frame |
| 输出 canonical JSON | 569–2483 B | 每宏事件；科学段累计 2,958,625 B |
| 原 receipt canonical JSON | 1234–3150 B | 每宏事件；科学段累计 5,687,278 B |
| live 进程峰值 RSS | 56,205,312 B | 整个 Python 进程，含 NumPy/输入/SQLite/证据；不是纯组件 RSS |

因此不能以 136 B、224 B、292 B 或 323 B 声称完整持久组件内存占用。当前极小数值核的研究 owner/host 成本显著，后续性能工作应保留全部语义和成本账本后再比较；本轮没有等算力或速度胜出的结论。原测量和直方图见 [COST_SUMMARY.json](execution_owner_v1/COST_SUMMARY.json)。

## 5. 完整原件与独立下载核验

完整归档为 `PAIR_OWNER_EVIDENCE_V1.tar.xz`，4,427,836 B，SHA256：

```text
d3cf32345eed810b2c20bb1a4df2f85a60bfda221897f2d9aae5c86a2d7c8b50
```

为保持每文件小于 500 KiB，发布 10 片：前 9 片各 480,000 B，最后一片 107,836 B。按 [ARCHIVE_INDEX.json](execution_owner_v1/ARCHIVE_INDEX.json) 的顺序连接即可重建原归档，不能独立解压单片。归档含 262 个成员：87 个原运行文件、124 个原源码及辅助文件、40 个原科学输入、1 个原库、9 个 provenance 文件及 1 份成员清单。payload 共 68,067,090 B，SQLite、JSONL 和日志均完整保留，没有用摘要代替原件。

远端新归档先逐成员核验；随后通过 74 个固定文件 version 的只读分块下载，在独立本地 `/tmp` 重建归档并核验全部成员 size/SHA。112 份资格源码、9 份数值源码和 40 个输入文件逐一匹配原冻结身份；核验时工作树中的原 112 份资格源也全部相同。

下载后的原始 checker 在新的本地进程运行，仍只解释整数规范并读取原 SQLite，未构造 owner 或调用 HIA。其 exit 为 0，输出与远端原 `INDEPENDENT_CHECK.json` **逐字节相同**，SHA256 `c1fe7f56a8c056e8623811c9956a42ddbbff7dfe49d9dd84df68cb909af32992`。检查前后四份 DB 和全部解包成员字节均未变化。记录见 [ARCHIVE_VALIDATION_REMOTE.json](execution_owner_v1/ARCHIVE_VALIDATION_REMOTE.json)、[ARCHIVE_VALIDATION_LOCAL.json](execution_owner_v1/ARCHIVE_VALIDATION_LOCAL.json)、[LOCAL_CHECKER_RUN.json](execution_owner_v1/LOCAL_CHECKER_RUN.json)。

## 6. 已闭合与仍未证明的边界

已闭合的是：两个真实 HIA 寄存器在同一个原研究 owner 下的完整 pair 提交、已提交状态的独立进程恢复、原 receipt 幂等重放、restore 后 epoch 防旧写、已知拒绝零调用、宏事件中途进程退出后保留旧 state 和 pending，以及本次固定输入子集的精确 cue/调用账本。

本轮未引入多 owner 协调协议；未解决无可信 readback 的 pending 自动恢复；未建立 Rust owner dispatch 或生产 agent 采用；未学习门控；未改变公平实验模型和统计证据；未证明一般 agent 稳定或实现 RSI。四个 lifecycle 进程是功能资格中的独立进程，不是四次独立科学重复；4096 个事件也不能作为 4096 个独立任务统计样本。
