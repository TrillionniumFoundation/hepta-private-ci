# 保存 Newton 两点运行：原字节与精确算术独立验收

## 结论及范围

**验收通过：31/31 项离线核对成立。** 被验收的原运行有18项资格检查全部通过；这31项是对保存原件的另一路径核对，不是31个新实验。本次复核没有导入或调用 editor、solver、driver 或原 verifier；新增 solve/query/fit 均为0。

这次闭合的是：同一个预先冻结目标下，保存的 F64/F32 Newton 编码分别取得真实严格点解，随后由各自实际 mean 计算并编码 clock，再经实际写入、读回与联合 rate/Fano 门接受。**生产采用仍为0。** 结果不扩展为通用权重编辑、整体训练优越性、真实用户收益或全域 BP 替代。

## 固定身份与来源链

- 新请求：`hcsn-joint-rate-fano-newton-completion-20261231-ed6d-v1`。
- 实际 execution：`acdb1ef4-a362-43ea-aefa-0dfe4ad4aef3`。
- 原件 Git 基线：`e06730e5416b708598fc3e6968afcb005a75b6a5`。新 driver/包装器以执行 manifest 的字节身份绑定，不冒称它们原已属于该提交。
- 执行 manifest SHA256：`7921b047773af268dc5f3be3c9036cd2484dd9cd3e3db213da152fbe9410c9b2`。
- 实际 wrapper SHA256：`56455364f876d84a3e2c88f2da628ffc3a1bbe41093e3f9709fd7aec44755d5b`。
- 原 `RESULTS.json`：602,796字节，SHA256 `00b0fec50ead5a2893e64253624091b10e27567921aa8883718cf19a1b12b2b6`。
- 事件日志：516个连续事件，4,972,716字节，SHA256 `9c93c8d80e59edc350f28a461d845226e2e7ba7e6d62ace8ba7ff6011c9c2ccf`；完整 gzip 顺序与校验读完。

重新读取22份冻结源及输入的实际字节，均与 manifest 相符，也与 worker 前后摘要、父进程开始/终结摘要完全一致。FIELD、原小域和保存 Newton 结果都没有被替换。原 EDIT_RESULTS 与外层 edit 完全一致；SUMMARY 是外层结果的精确投影。最终保存的17份运行/控制原件共 **6,182,451字节**，包括 WRAPPER_STATUS 自身，低于32 MiB。

## 目标和参数确实来自实际点解

用原小域结果重新计算得到 `r*=21/50`，`C*=(old point_C_hi+old normalized_target_domain_hi)/2`，`F*=C*(1-r*/5)^2`，与保存运行的精确 Fraction 完全一致。显示近似值为 C*=1.7292076132925007、F*=1.4509020231787524。这里没有使用扩大后的 monotone 域，没有改变 target/gate。

保存的 Newton 算术原件仍记0个新 ODE solve、1个解析提案，两个 encoding 的 `actual_moments_queried=false`。此次运行的 journal 和 query 则确实给出两个不同的严格点解，各自包含157步、一个 reset query 和一个 observation。实际 c 与预先固定编码逐字节相同。

| 项目 | F64 | F32 |
|---|---|---|
| 实际 c | `-1944653033727023/4503599627370496` | `-7244397/16777216` |
| 实际 clock | `1364183098875133/1125899906842624` | `2540989/2097152` |
| 实际参数对 hex | `bc9025459ba2dbbff4731184de62f33f` | `da14ddbef4169b3f` |
| rate 误差上界 | 7.5587255620541651e-13 | 7.4761045638031570e-10 |
| Fano 误差上界 | 1.9571899272136464e-11 | 1.6192628663928219e-8 |
| 原 rate/Fano 各自门 | 1e-9 | 1e-7 |
| 归一化 C 误差上界 | 2.3896862984402403e-11 | 1.9863156869657585e-8 |
| 额外 C 门 | 1e-10，通过 | 未新增该门 |

表中十进制只用于阅读。资格判定全部采用实际 query 的严格 mean/variance 区间和读回 s，以 Fraction 精确重算 `rate=1/(h+s*m)`、`Fano=s²*v/(h+s*m)²` 与 `C=v/m²` 的区间端点和最大目标残差，没有用显示浮点值判门。长有理数保留于原 RESULTS，紧凑回执记录其 canonical Fraction SHA256，避免重复数万字符而损失来源链。

两份 proposed 文件与对应 qualified 副本逐字节相同，并与写入记录、fsync/readback完成记录及摘要相符：

- F64：`5cbc7fade869b8c0fcf81d82f4ce41422ff4b2b1138c591acd2fe8f8b6a7b97f`。
- F32：`fe67cce0e4d6433e7f2a183c46861b55c4e38fd933081d39a75cfcbec70b34c0`。

## 原始成本和资源回执

最终计数恰为2 solves、314 steps、36,267 field-transform terms、40,192 coefficient rounds、911,856 recurrence products、1,554,300 residual products、2 queries、2 observations、0 bisection、4次写入尝试/4次完成、10项非 oracle 控制。逐条读取314个 step 事件，检查每步精确增加1 step、128 rounds、2,904 recurrence products、4,950 residual products，其他计数在步内不增长。两个 solve 的四状态严格初始化也逐式吻合。

原控制实现为九项拒绝控制写 start/completed 事件，第十项 overlapping-interval 控制只进入返回记录；本次确认十项记录及计数俱全，没有将九对事件误读为丢失一次控制。

实际 handshake、READY、GO、worker资源重读和终态绑定同一个 PID/PGID/start ticks。CPU affinity 为0；worker双 address-space限额768 MiB、CPU soft/hard为200/210秒、PDEATHSIG=SIGTERM、rounding=0。父进程最终双 address-space限额256 MiB，合计 address-space限额1 GiB。子进程实际exit0，并已由其所属父进程回收。

- 科学计时：22.10734331900312秒，包含原协议规定的终检，低于180秒。
- worker退出观测：23.059122347003722秒，低于240秒。
- wrapper计时：23.07039486499707秒，低于360秒。
- worker回执CPU：user 21.821762秒、system 0.352147秒；最大RSS 44,572,672字节。
- 父进程回收子进程的完整CPU账：user 21.867202秒、system 0.357019秒；与worker自身较早采样的计数分开保留。

原 worker终态 accepted=true、外层 science_accepted=true、source_unchanged=true。proposed文件本身未获准入；两个 qualified候选通过本次局部科学准入，所有层的 runtime_adopted仍false。实际执行场所是当前ChatGPT Linux CPU executor，没有声称Colab/Kaggle运行。

## 保留的解释边界

这是一次新请求的成功，不能把原 R12 的失败改写成成功。当前成本仅覆盖新请求；历史 R11 FIELD、矩/导数和初始化资格，以及原 R12 失败的消耗，不是零成本，也没有在这22秒中被重新计入。四状态导数计算真实存在，不能宣传为“不使用导数”。

本复核证明保存证据与冻结程序/协议一致，并独立复算了实际参数误差；它没有重新证明原严格 solver 的全部数学基础，没有生成新的观测数据，也没有扩展到其他目标、其他域或后继生产采用。

## 可复核交付

本目录的 `audit_saved_run.py` 是另一条只读验收路径，未调用被验收 driver/verifier；`AUDIT_EXECUTION.json`、`audit.stdout.txt`、`audit.stderr.txt` 保存其实际argv、exit0及日志。`INDEPENDENT_RESULTS.json` 保留31项结果、22源链、17份原件摘要、参数字节和精确值的摘要。原科学及控制目录分别为 `/tmp/hepta-newton-completion-ed6d-run001/` 和 `/tmp/hepta-newton-completion-ed6d-owned001/`，验收没有改写其中任何文件。
