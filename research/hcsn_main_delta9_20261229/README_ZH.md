# 主线已集成异构内核，后继学习另补六个文件

固定比较 [58ec5767 到 609a143a](https://github.com/TrillionniumFoundation/hepta-private-ci/compare/58ec5767e888efc6ec94903ceed564d693b0e72c...609a143a389f109c630f5b96b0b9ff3f30bb829e)。9 个提交和全部 90 份变更的 Git 对象已核对。主线根树为 9def33b95b82dcd046fc686daa6584698dd88dcd，codex-rs 子树为 943bbe1ad909bef56b2cd645e038f1c41473aeae。

## 应更新的判断

**INT-01 的核心已进入主线。** 当前主线能运行带角色约束的 Sparse 和 TemporalTrace，并使用共同日志。上游测试日志逐名数到 348 项通过、零跳过，三个直接消费者的编译阶段退出 0。测试后 cell_journal.rs 改了格式。四份归档日志、25 个最终源码和测试前清单的差异均可复核。上游测试数字不移给后续源码。

与先前[试验树](../hcsn_int01_20261229/README.md)相比，25 份主线文件中 17 份完全一致。其余八份以新主线为基础。[六文件补丁](SUCCESSOR.patch)只让 update、history、readback 三个入口识别不同内核，在原 mixed 测试中引入 next_snapshot，再加入后继和进程重启两个测试源。没有修改主线现有的 owner、kernel、journal 编解码或角色表。补丁仅在研究副本应用。

在构建脚本核对的三包试验树上，从 177 份源文件变为 179 份。实际执行 **332 项库测试，零失败、零跳过、零警告**，逐名摘要与上一版 COLD 相同，最慢采样用例另跑一次。测试临时目录为 tmpfs。旧版独立 ext4 结果[单列](../hcsn_int01_disk_20261229/README.md)。本次用例和上游 348 项覆盖范围不同，不可累加。实验不证明真实学习数据供给、自动采纳和普通用户端到端闭环。

## 审计范围

上游在 26b5b860 的另一套清单中列出 19,777 条文本、18,902 个对象及 3,132 条命中路径。重算发布清单和类别统计，并对全部 1,437 条 HCSN 主题路径实际读取、解码和核验长度、Git 对象与 SHA-256。累计 24,877,218 字节、1,342 个不同对象。1,306 条可与本研究早期对象记录交叉匹配。另 131 条通过本地已核内容或固定提交补取。统计覆盖依赖该主题索引。未独立重扫全部 19,777 份文本，不能与其他快照的 212 个大写整词命中重复计数。

主线另有 θ 选型。检查预登记内容、封存摘要、所报时间顺序、固定内存核和候选身份。读取原报告，未重跑一次性留出。其 1,024 个标量测试点上，原正谱 SSE 为 0.0070553，无正则为 13.10393，已锁定的 ridge_1e-8 为 2.082×10⁻¹¹。此信息仅支持特定解析目标。另行[预注册](../hcsn_theta_q24_20261229/PROTOCOL.md)整数部署检验。

## 复算

在研究分支根目录执行。MAIN 为 609a143a，SCAN 为 26b5b860 的独立检出。复算程序先核摘要和补丁，不执行外部仓库代码。第二组命令会生成干净的独立入口，执行时要求本机有离线 Rust 依赖和可按 Git 对象复用的三包源码。入口默认识别用户目录下 hepta 开头的仓库。可将脚本末尾的 roots 设为指定检出的 codex-rs 目录。修改入口后应自行保留新的脚本身份。

```bash
M=tools.hcsn.main_delta9_20261229
R=research/hcsn_main_delta9_20261229
python -B -m "$M.verify" "$MAIN" "$SCAN" > local.json
cmp local.json "$R/REVIEW.json"
python -B -m "$M.rebase" "$MAIN/codex-rs" replay
cmp replay/SUCCESSOR.patch "$R/SUCCESSOR.patch"
python -I -B - < replay/TEST.py
```

[实际测试回执](QUALIFIED.json)记录执行时间、编译器、依赖锁、程序摘要与恢复控制。[跨代比较](REVIEW.json)和[上游固定清单](SOURCES.json)供独立核对。