# 当前 catchup 只读诊断：独立 v2 资源续项草案

## 当前状态

仅准备源和预算，**未执行、未读取新增载荷、未运行资格或谓词**。原 v1 H `1a29f22796c-d253-c33d` 的 `SOURCE_EXTENT_LIMIT` / durable exit 1 已完整保留并发布在 private-ci `34e0255ed59aa47567c3c1f86d365de43942d8ae`。它发现 journal 为 53,092,563 B；0 journal 正文、0记录、0 E1–E6 求值。16 MiB 是该诊断的预设资源帽，不是生产业务拒绝原因。

本稿根据 ROOT 后续指示准备一个**独立**新事件 `wsp0b80-pocket4-current-catchup-predicates-once-v2`。它不继续或重放旧 H，不覆盖失败，也不改市场/模型/质量试验。协议 `execution_authorized=false`，执行仍待 ROOT 审阅。

## 最小差异

| 项目 | 原 v1 | 新 v2 草案 |
|---|---:|---:|
| journal 物理字节帽 | 16 MiB | 64 MiB |
| 四文件物理总帽 | 16 MiB +40 KiB | 64 MiB +40 KiB |
| decoded journal | 64 MiB | **64 MiB，不变** |
| 原记录 / gzip member 上限 | 65,536 | **65,536，不变** |
| 单记录字节帽 | 256 KiB | **256 KiB，不变** |
| 选中事件 / 字符串总帽 | 8,192 /16 MiB | **不变** |
| CPU soft / hard | 20 /21 s | 40 /41 s |
| 成功验收 CPU | <19 s | <39 s |
| alarm / 成功验收 wall | 25 /<24 s | 190 /<180 s |
| H 外层 timeout | 30 s | 210 s |
| AS / H MemoryMax | 384 /512 MiB | **不变** |
| affinity / CPUQuota / nice | 1 CPU /25% /19 | **不变** |
| 输出、NOFILE、NPROC、审计门 | 64 KiB /64 /1 /只读 | **不变** |

在25% CPUQuota下，39秒CPU名义上至少需要约156秒墙钟，因此原25秒alarm不能作为新资源方案。新180秒验收与190秒alarm留出有限I/O/调度余量，210秒H覆盖解释器启动/退出。这个预算是固定的停止条件，不是由原0.02秒早期失败推算出的解析吞吐保证；系统争用、未知格式或数据界仍可使事件失败。不会依据结果加时或换key。

输入仍以8 KiB块流读；每次解压输出最多8 KiB，单行最多256 KiB，未选中记录解析后即释放。最多8,192条选中事件，保留字符串总计最多16 MiB；没有把53 MiB文件整体装入内存。384 MiB AS与512 MiB cgroup保持，未声称单靠字符串帽能给全部Python对象精确RSS上界。

## 固定路径、当前稳定状态与历史比较

新源常量 `PRIOR_FILES` 来自已经保存的原 `RESULT.json`，没有新增远端读取。四个路径固定；各次打开仍严格检查 regular、owner、mode、nlink 和 no-follow。前三个小文件完整SHA必须与原已读值相同；先前存在的checkpoint现在缺失也停止。journal必须保持已见精确size 53,092,563 B，不能利用新64 MiB帽读取增长后的文件。

旧stat各字段——dev、ino、size、uid、gid、mode、nlink、mtime、ctime——都与新打开时的值比较并输出 `prior_stat_matches`，但旧stat整向量不再作为准入门。尤其旧ctime的变化不能当作旧内容改变的证明；dev/ino/mtime差异也只作为明确的历史比较记录，不伪称此前读过journal正文。这正是当前稳定快照诊断与原调用复现的区别。独立的当前owner/mode/no-follow与journal精确size门仍然有效。

本次新打开后的完整stat必须与流读结束后的同一descriptor及路径指向完全相等；变化则停止，不对不稳定输入给出完整业务判断。三个小文件核原完整hash，journal上次只有stat、没有hash，本稿只在本次完整流读后生成新的当前内容SHA，不追认v1或历史exit6的内容。多个文件分别稳定仍不是全局原子快照。

根指出上述范围问题之前的未执行草案完整保存在 `pre_review_old_stat_gate_v1/`，最小修正见 `PARENT_SCOPE_FIX_SOURCE_DIFF.txt` / `PARENT_SCOPE_FIX_PROTOCOL_DIFF.txt`。没有新H或载荷预探测，也没有改解析、六谓词或隐私规则。原v1未完成终前稳定门的事实不回填。

完整原53,092,563 B journal在64 MiB帽内，余量为14,016,301 B；实际v2仍要求原精确size，不把这段余量当允许文件增长。若它是压缩流且解码超过64 MiB、记录数超过65,536、选中事件超过8,192或其它界限触发，仍拒绝并保留实际成本，不读取一个前缀就宣称完成原业务规则。

## 业务语义和隐私不变

对31个函数/类做纯AST静态对照，仅 `check_time`、`open_input`、`source_chunks`、`main` 因资源或输入身份门变化；其它函数完整AST相同。配置解释、HFX/HFXR1、JSONL/串联gzip、字段缺省、checkpoint筛选、五类生命周期事件、去重、partial、零成交取消、六类拒绝及原先行返回次序都未改。`classify` 与整个 `journal_events` AST逐字结构相同。

不调用生产`Replay/Init`，不导入服务模块，不读取授权/fence/token，不扫描目录，不发broker/行情/网络/服务请求。账户、现金、订单和事件正文只用于本机内存比较，输出仍限脱敏谓词/计数/文件整体身份；完整性失败不当作“无冲突”。正常输出仍先计64 KiB累计帽，外层不可预期异常只留原固定ABORT行。

即使本次成功，结论也只限当前固定配置来源的完整投影。原历史exit6缺同批输入摘要，不能被新快照追认；当前进程environment仍未读，不声称全原生parser/runtime等价或生产可恢复。任何业务或格式错误保持真实结果，不合成baseline、取消或成交证据，不放宽原风险门。

## 审阅包

`V1_TO_V2_SOURCE_DIFF.txt`、`V1_TO_V2_PROTOCOL_DIFF.txt`给出完整差分；`STATIC_REVISION_CHECK.json`记录仅AST核对，`PRIOR_INPUT_IDENTITY.json`记录原脱敏输入来源。`H_REQUEST_DRAFT.json`是意图封套，内含准备好的工具参数，但外层明确未授权执行。唯一执行前仍需冻结状态/源与协议SHA并保存原审批；当前没有任何新H job。
