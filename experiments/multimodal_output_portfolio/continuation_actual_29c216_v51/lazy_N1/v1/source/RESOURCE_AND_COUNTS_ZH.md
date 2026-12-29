# 有限资源、调用账和未观测范围

## 一个绑定只调用一条新路径

本入口不循环 02/03、不枚举 action/sign、不建立八个 child，也不运行原 N2 objective。root 在绑定中只选择一个真实已有 F、一个新 key/output 和一种随机词来源。最小首例是固定端点 V/minus/ASCII33；Stop 是单独的新调用，不是首例失败时的 fallback。

| 实际阶段 | 固定原接口 | Stop | paid |
|---|---|---:|---:|
| 旧 F 原件核验 | `completed_unit` + `complete_readback` | 0 新模型调用，完整旧 12 calls /42 captures /44 frames | 同左 |
| 四输入 admission | `Recorder` 中 4 decode +1 packet | 5 | 5 |
| 原 checkpoint 恢复 | 1 file +1 whole NPZ +58 arrays +3 owners | 63 | 63 |
| 新 prefix | prepare_root 6 +common 8 | 14 | 14 |
| raw/parent 与 actor policy | 2+2 | 4 | 4 |
| 仅所选 physics | actor1 +kernel1 +drive1 +16 steps +Rollout1 +compose2 | 0 | 22 |
| 原四模态输出 codec | compose1 +serialize4 +decode4 +visible-check4 | 13 | 13 |
| 独立 ActiveStep primitive | candidate +exp +expm1 | 0 | 3 |
| 全部上述 Recorder calls | 不含 ActiveStep | 99 | 121 |
| Recorder +ActiveStep | 仍不是所有 Python 函数或硬件操作 | 99 | 124 |

Sampler 另有两个实际 strict log-law：5-action 与该选中 node 的 94-text，共 99 exp interval、198 exp endpoint、2 log-normalizer interval 和2 ln2-series。每个 log-law 保留原独立 100000 arithmetic-operations 上限；完整原 counters 随 return 保存。paid 另有一个 exact q/p normalization，不重新执行原 event kernel，也不把新 CDF counts 当旧 worker 的 q/p。

固定词时完整 sampler records 为 Stop210、paid214；OS 词时为214、220。Stop 不请求 event entropy；两种模式都只有一个 text draw。每条记录先保存完整原字再读回并 ACK。存在未来失败时只保留实际发生前缀，不按理论成功计数补齐。

## 规范费用与额外真实工作

旧 cash 公式不改：Stop=`static_total[15]+critic`，paid=`dynamic_root+current[m]+terminal[m]+critic`，原 cash cap=1/16。candidate/flow 的 P 在 terminal 中只计一次。新 budget plans 是能力/额度账，不是硬件时间价格，也不授权取 target。

旧规范 tariff 没有校准的真实新增工作包括：两次 Q192 law preparation、随机词获取、完整 sampler 写入/读回、独立文本数组复制 64×257 个词及94次置零/1次置一、历史 F/源码/NPZ 全字读取、全部新 typed 保全、ZIP。以上不隐藏到“零成本 inference”，也不虚构另一个现金价格。原 encoder 的实际模型花费仍属于旧 F，不因复用保存值而退款。

`PROCESS.json.observed_stages_including_IO_and_retention` 分别记录 source/runtime、旧 F 读回+新 packet 解码、checkpoint 恢复、新 selected execution+codec 四阶段 wall/user/system；每段都包含它内部的 I/O/验证，不把这些时间标成纯算子时间。总 RSS/wall/CPU 也是未来运行观测槽。

## 硬门与保全上界

单进程单 CPU，Python3.12，AS=3GiB，CPU soft/hard=840/900s，work=900s，closing=180s，绝对 wall≤1080s，外层 normal=1140s。work timeout 先锁存 expired 并武装 `min(entry+1080, now+180)` 的硬退出，再抛错；closing 之后不恢复 work、不重新给额度，最后直接 `_exit`。硬截止仅保证之前已耐久的前缀；不保证失败时一定来得及产生 receipt。

原 typed Encoder/GraphView、单图/part/word/dense/stencil 限额全部保留。本 outer 进一步限制 captures≤1024、evidence文件<12000、unique raw≤1GiB、evidence≤1GiB（正常写入预留64MiB用于收尾）、sidefiles≤192MiB且≤2048件、单件≤96MiB、sampler≤16MiB且≤600 records、ZIP≤2GiB，开始前可用盘≥4GiB。原档源闭包每个≤64MiB、≤1024文件。没有根据这些硬门宣称实际峰值已测或必然成功。

源/输入/最后完整全档读回是必要成本；本版没有并入仍在独立资格的缓存后继。老全枚举与本版单路径的静态操作数之比不能冒充性能测量。

## 实际完成条件

要产生成功 receipt，必须同时具备真实 F 成功 normal/原完整 archive/typed 来源、所有新返回的完整 ACK、原 owner 前后身份、实际 core/active/codec 所选账相等、全部 sampler records 读回、Store.complete_readback、四源 before/after 相同、全 ZIP 每成员 SHA/CRC/EOF 和最后完整关闭。单独的 `run/RESULT.json.math_passed` 不是外层成功。

这仍是执行候选：没有作者执行、资格或速度结果；不包含 Agentd commit、完整长期 stop policy、全部输入支持、任意新模型或多步误差证明。
