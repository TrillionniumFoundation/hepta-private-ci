# 固定 guarded actor：短三臂实际结果与边界

## 实际结论

本次唯一完整测量 H0，22 个原输出共 1,024,468 B，全部完整回收并逐件通过原 manifest SHA256。独立只读验算 46206 项通过，没有重调参数、重复 target/Reader 调用或重做 owner/encoder/fit/teacher/NDU。

- 材料化：rog / 1a2ba1e5900-49c7-2147，digest 781fdcb8af7f31dfe28c25fedbbf4cdc782e43ff6a4bcc3ee243e3a36f036b51；H0、34,068 B stdout、空 stderr、双 EOF/complete/durable。
- 测量：rog / 1a2ba1f3aa1-49c7-215d，digest 82df4610b7024aeb77aacba31c55b49dcd165ad012333446affcb644d377e514；H0、183 B stdout、空 stderr、双 EOF/complete/durable。
- 源包 fd2bbe355fcc89281ef078e5c7df2b696d22822d，1,057,190 B / a065dc3fd14b63883fab9ade3b8b34760b771e9a9b7f8d5aee520639284130ca。
- 当前参数为已经通过 240 行与真实 owner 的 guarded 更新：25,632 B / 3e6618136cc1fa0ebcd934eb7dde67833062441df15676afe9aa7af82c7e6b7f；本次不改变它。
- 原 generic ELF：30,152 B / 5f8e536ab3fdf602b8f7c141afe44461e6702140ffe6cba2c5799cb73d545124；零重新发射。

## 原 v1 缺陷保留

v1 仅材料化 H0（rog / 1a2ba17cbcd-49c7-20d9），benchmark 从未 dispatch。Root 源审发现 native_event 实际写 BENCHMARK_JOURNAL.jsonl，而三个 inherited created/close 位置仍为 NATIVE_JOURNAL.jsonl；如果执行会在收尾失败。旧源包 4b9f82b82305a815ff22e3a8c14c317c0b91a333 及其完整材料化原件保留于 v2 source bundle，不计为已测量。

v2 仅修三个日志名并迁入新 namespace/key，保护集合增原 v1 的 12 个源，共 61 原件；entry 仅 root 字面变化、数值 kernel/六 helper/ELF 全部原字。三文件 delta 6 hunks +7/−7 正反重构通过。12 个新文件/9 次语法编译；新源 145,030 B；材料化 read_requested=23,345,250、read_returned=23,344,958、write=145,030，161 opens/closes，15 fsync，0.067080215 s。没有覆盖旧文件或测量前缀。

## 数值与实际工作

固定每臂 warmup 1 + measured 3；每 pass 原顺序 240 行。12 pass 共 2,880 行。所有 11,520 分数、2,880 selected 与当前原 READOUT 全等；Python 两臂合计 15,360 个原 projection 分量全等。HIA 960 次调用均 status 0，4,800 个 u64 output words 按 little-endian/two's-complement 独立解码一致，参数/输入/输出 guards 全部未变。最小合法分数间隔 2074 Q24 ticks、最终 clip 0。

| 计数（含 warmup） | 原 Reader | Python fused | HIA fused |
|---|---:|---:|---:|
| 实际行数 | 960 | 960 | 960 |
| 实际 critic HEAD | 7680 | 0 | 0 |
| 实际 native call | 0 | 0 | 960 |
| 侧乘项 | 11796480 | 2949120 | 2949120（源码语义，不是机器指令计数） |
| control 乘项 | 122880 | 122880 | 122880（同上） |

task HEAD、stateful owner、encoder forward、fit、flow 均 0。上一 owner 的 896 logical HEAD reservation 不计为真实调用；本次 7,680 才是原 Reader 的实际计数。原 ELF 一次加载，27 journal record 全部 fsync 并完整回读。11 observed source、22 input、72 runtime file、94 module 首末全部按原门一致；实际 43 selector 都未设。12 源（另含 freeze）与材料化完整接合。

## 原轮计时

单位 ms；只把 measured 三轮用于后面的总和比值。warmup 原轮仍完整保留。下表的 compute 包含 Python loop/counters、原 Reader 内部门、或 HIA ctypes API dispatch；HIA buffer decode 在计时后单列，Python 返回对象创建属于其自身 API。

| ordinal | warmup/round | arm | compute wall ms | compute process CPU ms |
|---:|---|---|---:|---:|
| 0 | warmup | original_reader | 492.651997 | 485.243318 |
| 1 | warmup | python_fused | 93.949177 | 93.772377 |
| 2 | warmup | hia_fused | 13.733262 | 13.645517 |
| 3 | 0 | original_reader | 475.339931 | 474.695175 |
| 4 | 0 | python_fused | 87.607173 | 86.718191 |
| 5 | 0 | hia_fused | 13.846383 | 13.058908 |
| 6 | 1 | python_fused | 88.124651 | 87.198310 |
| 7 | 1 | hia_fused | 12.987326 | 12.183111 |
| 8 | 1 | original_reader | 472.332465 | 468.777973 |
| 9 | 2 | hia_fused | 13.927555 | 13.656658 |
| 10 | 2 | original_reader | 466.231722 | 466.182420 |
| 11 | 2 | python_fused | 86.407389 | 86.125342 |

| measured 三轮合计 | wall ms | process CPU ms |
|---|---:|---:|
| original_reader | 1413.904118 | 1409.655568 |
| python_fused | 262.139213 | 260.041843 |
| hia_fused | 40.761264 | 38.898677 |

合计 wall 比值 R/P = 5.393715，P/H = 6.431086，R/H = 34.687445；CPU 比值分别 5.420880、6.685108、36.239165。全部原 ns 整数与每轮 paired numerator/denominator 保留，不仅保留这些小数。

这些是同一主机、同一固定有限数据、单次已登记顺序的描述。R/P 同时包含删除已知零 query/key 与重复投影计算的算法改变，以及原 Reader 与 fused API 的校验、计数和对象差异；不能把全部比值归因单一指令。P/H 实现同一个 fused 整数数学函数，但仍包含 Python 整数/检查和 ctypes 入口差异。三轮轮换只缓和顺序效应，没有统计显著性、跨主机或未来样本保证。

## 准备、解码和持久化仍是真成本

完整 RESULT 与各 PASS 保存 input whole reads、registration/public pack、ELF inspection/load、native buffer allocation/reset、attempt journal、compute、decode/validate、persistence/return journal 全部 wall/CPU。观察器两个阶段也单列。计时器开销未扣除；这些分量不冒称无重叠的完整 wall 分割。

本次 elapsed_before_result=2.710986959049478 s；RESULT/MF 最终写入和 H 终态另由原 H 收尾证据补足，不用该数替代完整端到端时间。该时间不包含远程调度/日志下载时间。原已冻结 nominal owner 1-unit service clock、8HEAD+4control 费用、故障 law 和 NDU 均未重定义。

## 验算与保留

原始 22 个文件、所有 binary range/多文件回执、两个原 H start/status/read、材料化三页 stdout、所有 exact request、v1 lineage、完整 283 行只读验算源码均随自然 actual bundle 保留。最初一次 small-file 请求返回 INVALID_ARGUMENT；随后读取确认其中 RESULT 为 85,707 B，超过该接口单文件 65,536 B 上限。其完整原错误响应也保留，随后通过 version-pinned binary ranges 全读，没有新科学执行。

实际 H120/1GiB/CPU100/nice15；代码 work90/final110、CPU100/110，原预算没有改变。IO before RESULT：254 opens=closes，read_requested95,615,203 B、read_returned74,702,912 B、written936,124 B、47 fsync attempts，均在原帽内。最终两个输出与目录 fsync 由 H0/full/durable 接合。

| 独立验算组 | 检查数 |
|---|---:|
| inventory | 2 |
| manifest | 1 |
| output-whole-pin | 22 |
| file-origin | 22 |
| manifest-pin | 21 |
| H-identity | 2 |
| H-request | 2 |
| H-terminal | 2 |
| H-durable | 2 |
| H-stderr | 2 |
| H-raw-page | 4 |
| H-raw-stderr | 4 |
| H-stdout-complete | 2 |
| H-summary | 1 |
| run-complete | 1 |
| zero-new-science | 5 |
| scope | 1 |
| materialization | 1 |
| materialization-full-identity | 1 |
| materialized-source | 12 |
| frozen-source | 11 |
| source-before-after | 1 |
| source-materialize-join | 11 |
| source-metadata | 11 |
| input-before-after | 1 |
| input-pin | 22 |
| input-materialize-join | 22 |
| runtime-complete | 1 |
| runtime-field | 16 |
| runtime-profile | 1 |
| runtime-file | 72 |
| actual-unset-selectors | 1 |
| duplicated-observation | 6 |
| original-input-bytes | 11 |
| accepted-data | 1 |
| input-row-join | 240 |
| input-expected-join | 240 |
| parameter-registration | 1 |
| public-registration | 1 |
| native-complete | 1 |
| native-ABI | 1 |
| fixed-schedule | 1 |
| journal-load | 1 |
| pass-complete | 12 |
| pass-timing-scope | 12 |
| pass-summary | 132 |
| pass-summary-pin | 12 |
| raw-timing | 60 |
| Python-no-native-status | 8 |
| Reader-exact-work | 4 |
| cumulative-native-count | 12 |
| journal-pass-attempt | 12 |
| journal-pass-return | 12 |
| row-identity | 2880 |
| row-score-shape | 2880 |
| actual-four-scores | 11520 |
| actual-mask-selector | 2880 |
| projection-shape | 1920 |
| actual-eight-projections | 15360 |
| fused-exact-work | 4 |
| native-pass-status | 4 |
| native-buffer-identity | 960 |
| native-raw-shape | 960 |
| native-raw-word | 4800 |
| native-no-fabricated-projection | 960 |
| all-real-work | 1 |
| retained-minimum-margin | 1 |
| aggregate-counts | 1 |
| journal-close | 1 |
| ratio-count | 1 |
| raw-paired-ratio | 12 |
| bounded-IO-time | 1 |

本包不宣称通用 backend refinement、旧 K256 181 项证明适用、Rust/Cell/live 采用、模型吞吐提升或物理费用收益；Root 的最终独立复核仍为另一个阶段。
