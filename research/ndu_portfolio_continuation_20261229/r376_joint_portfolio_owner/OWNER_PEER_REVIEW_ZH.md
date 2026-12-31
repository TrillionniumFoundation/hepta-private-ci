# 外层 V2 CPU120 owner：谓词计数、三个保存快照与终态独立复核

状态：SOURCE_ONLY。此次仅全文读取既有冻结源码并逐分支核对；没有导入科学模块、求解风险、调用 isqrt、执行优化器、启动模型或 provider。此稿不修改原冻结包。

## 1. 精确来源与范围

外层科学 V2 完整九件：Git blob 1bef117e6d1493a7deac94bfad6e0e05528515df，62549 B，SHA256 39743971d2360dd14c57a2b741f597b1f34eb05b13df485272e2eece0d5114c7。已全文读 portfolio_checks.py、qualify_portfolios.py、retention.py、independent_checks.py、六例菜单及内层接口。

专属 owner 完整十二件静态输入：Git blob f3583aacaf118abbd80f6e86397dc088841bc1fd，191699 B，Root 全文取回所核 SHA256 3d3d6901a83a523d6f438dcc86d58b21e35f35db2a678f5948e59145f1b88534。此子代理再次全文 fetch 与缓存原字比较相等。OWNER_VALIDATE.py 单件 c7a73579512b679d5196764d9ffd7cd33861d1d5，16116 B；此稿还全文复读全部五个 owner 模块、bootstrap 和静态 builder。

未发现本次所查三条接线中的阻断错误。最终入口的 AST、组装字节及环境执行仍由 Root 正常静态装配和后续 once-run 判断，不能由这份纸面复核替代。

## 2. 六例成功路径的完整谓词计数

令 N 为固定名义 law 的原子数，E 为该例已完成风险评价数，M 为已严格接受的更新数。六个冻结 p 全部严格正，因此内层 checker 的零名义质量分支在这批菜单不触发。

内层 independent_checks.verify：

- 分支前固定 14 项，另每原子 3 项（q 非负、活动性、区间）。
- beta=0 增加 4 项，再加期望 active/equality 2 项，合计 I=20+3N。
- beta>0 增加 3 项分支/尺度/阈值、每原子 3 项 KKT/严格前缀、8 项 chi/目标/截顶关系，再加期望 active/equality 2 项，合计 I=27+6N。
- 外层构造的 inner_case.expect 仅含 active、equal_original；不会暗加 expected_q/value/value_quad 项。原外层闭式 alpha/value 由外层自己的断言处理。

外层 portfolio_checks.verify：

- 固定 15 项：评价循环前 5 项、initial/bounded_moves 2 项、更新循环后 8 项。
- 每评价除内层 I 项外有 8 项；若 expect 有 alpha 加 1，有 value 加 2。定义 X=1_{alpha}+2*1_{value}。
- 每个已接受更新恰 11 项：共同的 7 项，加 next_evaluation、candidate_identity、saved_value_gain、accepted_strict。
- 成功状态要求 GLOBAL_GAP_REACHED，所有更新 accepted；故 M=E-1，完整谓词数为
  C=15+E(I+8+X)+11M。

逐例公式如下。它们是源码计数，不是虚构的实际评价次数。

| 固定例 | N | I | X | C（成功时 M=E-1） |
|---|---:|---:|---:|---|
| P00_exact_quadratic | 1 | 23 | 3 | 4+45E |
| P01_two_output_hedge | 2 | 39 | 3 | 4+61E |
| P02_four_output_active_face | 4 | 51 | 3 | 4+73E |
| P03_asymmetric_joint | 4 | 51 | 0 | 4+70E |
| P04_random_cost_orientation_a | 2 | 39 | 0 | 4+58E |
| P05_random_cost_orientation_b | 2 | 39 | 0 | 4+58E |

OWNER_VALIDATE 逐例同时接合 audit.check_count、checks 数组长度、所有布尔值、名字唯一性及 summary.checks；risk/isqrt 数分别要求 E 与 beta=0 时 0、否则 E。总风险数最多 774，总 isqrt 数最多 645。owner 返回的 checks_reported 是六个 case audit 的总数，不另把两个 cross_case_checks 混进这一计数；两个跨例条件由独立字段逐项要求 true。

GRID_STALL_UNRESOLVED、VALUE_IMPROVEMENT_UNRESOLVED、UPDATE_BUDGET_REACHED 在 V2 scientific checker 可有完整数学记录，但 finite_global_gap_achieved 不通过。owner 成功路径明确排除这些状态，不把“记录一致”误写成“达到全局 gap”。

## 3. 三个保存快照不是自包含终态

V2 文件写入顺序为 START、六组 result/audit、RESULT、FINAL，随后 science stdout。共有十三个普通数据文件和两个终态文件。

### 3.1 RESULT 的快照

RESULT.phase=BEFORE_RESULT_FILE_WRITE。其 retention_before_result 只能包含十三个普通文件，不能声称 RESULT 自身已写完。

owner 从真实读取的十三件原字计算 pins，并要求 retained_before_result 与 successful_files 同此完整映射；attempts 的键集合也必须恰等于十三件。每个 attempt 必须：

- expected_bytes、write_return_bytes、observed_file_size 与实际字节数相等；
- expected_sha256 与实际原字 SHA 相等；
- status=COMPLETE、readback_matches=true、close_returned=true、errors=[]；
- final_file=false。

### 3.2 FINAL 的快照

FINAL.phase=BEFORE_FINAL_FILE_AND_STDOUT。其 result pin 必须等于实际完整 RESULT 原字，并且 full_result_retained=true。快照必须恰含上述十三件加 RESULT，不能声称 FINAL 自身已完成。

同样逐件核 attempts。RESULT 必须 final_file=true。十三件先前完成的 attempt 字典须与 RESULT 快照逐字结构相等，不允许在后续快照中改写早先失败为成功。

### 3.3 stdout 的快照

科学 stdout 必须为有界、完整、换行结尾的单个 JSON，stderr 为空。stdout.retained 与 retention_after_final 必须恰含十五个实际文件。FINAL 的真实 pin 至此才被接受。RESULT attempt 在后两个快照间须相同；十三件数据 attempt 在全部三个快照间须相同。

三个阶段均分别核数据预留、终态预留、全部预留和实际 write 返回字节和。成功时这些和与对应实际文件长度一致；普通数据不超过 16 MiB，终态不超过 8 MiB，合计不超过 24 MiB。失败时原 retention.py 先全额计费再创建，失败不退款；owner 不把失败快照套用成功等式，而保存实际 partial/unknown 状态并判失败。

## 4. phase、退出和成功的关系

单独某个文件的 passed=true 不是最终接受条件。这是必要的时间顺序，而不是遗漏：

1. RESULT 可以在科学计算成功后写出，但随后 FINAL 失败。
2. FINAL 可以写出 passed=true，但随后 stdout 写入失败。
3. science stdout 可完整成功，但 bootstrap 最后一次文件写入、关闭或原源复核失败。
4. child 可 exit 0，但 owner 保存、读取、归档或最终 stdout 仍可能失败。

完整 owner 成功要求同一个运行的全部条件相交：六例真实成功记录与完整快照；bootstrap START/FINAL 的准确 phase 与源前后身份；观测到整数 SystemExit(0)；child 被回收、returncode=0；stdout/stderr 双 EOF，无溢出；owner 全局 primary/secondary/cleanup 为空；归档 ZIP 逐件 CRC/原字核同、七分片拼接回读相等、parts manifest 完整落盘。

OWNER.json 的 status_before_final_stream 仍只是该文件写入前的状态。正常收取还必须接最终 owner stdout、owner 退出码和外层双 EOF/normal lifecycle；源码明确保留这个前件。若 owner 写入关闭后发生错误，E 非空，最终 status/return code 不能继续 PASS。若最终 stdout 部分写出后失败，返回非零并尽量保留失败 stderr，不能以此前文件的 PASS 抵消。

这些是本入口接受结果的充分条件。它们不是数学真命题的必要条件：一个数学上正确的六例运行也可能因归档、时间或保存失败而被本入口拒绝。

## 5. 失败路径与容量接合

RetainedOutput 对每个名字只允许一次 attempt；ordinary 文件在 16 MiB gate 前拒绝，两个 final 文件各自 4 MiB 空间预留，不把未完成写入算成完成。RESULT 写失败仍尝试 FINAL；两者失败仍尝试有界 science stdout。完整原 primary 与各 retention failure 继续保留，不将保存失败改写成数值失败。

owner 保存目录中已存在且在合同内的 partial 文件原字。缺失、未读到、读到但不能归档分别列出；missing_results_do_not_mean_zero_work=true。超合同对象不伪造完整保存。源前后检查、child 回收、双流关闭及 archive 失败都进入同一个错误账本。逻辑 ZIP 完整不等于科学通过；parts manifest 显式标记这一点。

ZIP 仅在有界 seekable BytesIO 内构造，STORED、无 extra/comment、allowZip64=false。整 ZIP 不落盘再复制；七个分片合计才计一次。48 个成员、UTF-8 名字最多 256 B 的 header 界为 28246 B，预留 32768 B。最坏逻辑 ZIP 26001410 B；全部本入口拥有的物理文件 52232196 B，小于 56 MiB；11 个外部工件合计 26427396 B，小于 normal 32 MiB。这里没有声称全进程树 RAM 或任意外层文件都受同一个 56 MiB gate。

## 6. 结论与下一步

此次手工逐分支复核支持原计数公式、三个完整快照接合和延迟失败不能进入最终 PASS 的设计，未要求更改已冻结 V2 科学源或菜单。Root 可继续既定静态组装与一次正常 Colab 资格。实际成功评价次数、原字大小、耗时及 provider 终态尚须由该真实运行给出，不能从本稿回填。
