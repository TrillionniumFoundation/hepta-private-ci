# 7fc 固定源码原生门：已通过的 CLI 用例与未通过的 Rust 门分别保留

本记录只描述提交 `7fc137fc80b118c100da7fd0e87f6930f23cc8c1`，树 `aa7abf4ff1ca3e6a5af1ee832d3c3fc70500baf2` 的实际执行。两项必要二进制构建成功，CellPopulation 的四项 Python 子进程用例通过；三包 `just test` 在测试汇总出现前以 254 退出。完整日志和原任务终态均已收回，内层退出原因仍未确定。本记录不把成功构建或四项 CLI 用例计为三包 Rust 测试通过。

## 固定身份和执行边界

隔离工作树从正常双亲合并 `2b55a58b305c3ade03786d8e1d0f8602ba96d284` 建立。按仓库要求执行相对于主线 `e833fb60650dc4c79dd7c9b68e11ccc27fa62494` 的格式门后，只得到两个格式文件的差异；这些精确字节已随 `7fc` 发布，再将隔离工作树固定到该提交。`FINAL_SOURCE_MANIFEST.json` 记录 243 项输入文件，门前及门后逐项校验，门后没有变化，Git 状态为空。

所用 Rust 为 1.96.0，cargo-nextest 为 0.9.137，just 为 1.51.0。`Cargo.lock` SHA256 为 `6b84e0ff635464845fe5ce1fd95cedc72f3837bfbc3cd98c2210b3a706392997`，门后保持一致。沿用前轮明确记录的同一个 `CARGO_TARGET_DIR`，保留旧已测工作树；没有把新工作树的默认 target 当作共享缓存。新预检发现缓存里的 `codex` 路径当时不存在，这只记为必要 helper 缺失，并未归因为业务源码错误或擅自判断缓存消失原因。

预备阶段的网络 fetch 超时和遗留 shallow lock 也保留了独立失败回执。确认原相关任务已终结、仅新隔离工作树没有相关活进程后，保留遗留锁原件，导入经 SHA256 和 `git index-pack --strict` 验证的精确 Git 对象包，得到已发布的同一提交及树。此恢复未替换 Git 对象内容，未变换源码，也未重新发送未知状态的构建或测试任务。

## 实际结果

| 项目 | 结果 | 证据边界 |
|---|---|---|
| `cargo build --locked -p codex-cli --bin codex` | 退出 0，902.786 秒 | 必要辅助程序构建 |
| `cargo build --locked -p codex-hepta-neuron --bin hepta-cell-population` | 退出 0，30.824 秒 | 正常 CellPopulation CLI 构建 |
| `scripts/test_hepta_cell_population.py <实际 CLI> -v` | 四用例全部通过；用例汇总 0.850 秒 | 实际跨进程读写、恢复与版本一致性断言 |
| `just test -p codex-hepta-infer-core -p codex-hepta-infer-worker-host -p codex-hepta-neuron --test-threads 1 --retries 0` | 退出 254，313.036 秒；没有 suite summary | 三包 Rust 门未通过，不能报通过数 |

四项 CLI 用例分别检查并发 open/install/reopen 不混合成员、截断尾恢复与完整非法帧拒绝、第二成员非法或陈旧 CAS 等拒绝操作不产生变化，以及旧请求与新请求在不同进程中各自使用完整版本。这里的“四项”是测试用例数；每项会调用多个真实子进程，不能等同为只有四次进程调用。此前发现的 fixture 顺序问题是在静态审查后修正，未声称曾观测到修正前的子进程失败。

构建所得 `codex` 为 565,222,448 字节，SHA256 `d312dbebe655cf5d3a4dbd55b8c2aa425ef7d9229cbfbcc3c6ec7db0f297826b`；`hepta-cell-population` 为 2,260,272 字节，SHA256 `9345f8d3b1c4561bfbbbb3942272d987e1847781f7e64fa9809fa0310c0ff73d`。这些是 `7fc` 的二进制身份，不能移记为后续提交的重建结果。

## 失败定位及不确定性

原三包任务 `1a292a3f816-774e-be92` 的完整 stderr 为 87,704 字节，SHA256 `2c08b67f549755379b2c2d57b2c03528d392afc5cc429a86f56c675675981e19`。完整扫描没有发现更早的 rustc error、panic 或测试汇总。第 1,118 行首先出现 `recipe test` 退出 254，下一行才出现 `Broken pipe`；前文仍在编译依赖，并包含删除已不存在的旧 incremental 文件的 warning。

原监督器终态明确为 exit 254、未超时、未取消，stdout/stderr 均完整、同步并持久保存。只读取得同一任务的 launch、child、started、exit 和 witness 原件，身份与终态 SHA 一致；又仅查询该任务自己的 systemd unit，在限定时间窗口得到四条 journal 记录：启动、主进程以 254 退出、`exit-code` 失败、资源汇总。该窗口没有 signal、kill、timeout 或 OOM 记录。unit 随后已卸载，`systemctl show` 对 not-found unit 给出的默认 success 和无限制值不能作为其历史状态证据。

仓库启动脚本直接返回 `subprocess.call` 的结果，再交给 `SystemExit`。POSIX 的负返回值可能在这条包装链中变成 254；但本次没有记录内层 child 的原始 wait 返回值，也没有 signal 发送方的权威记录。因此信号中断仅是相容解释，不能作为已确认原因。`Broken pipe` 本身也不能证明是源码错误、内存不足或执行器错误。后续验证即使成功，本次失败仍应保留。

## 原件与公开派生表示

`REQUIRED_BUILDS_RESULT.json` 和 `MERGED_GATES_7FC_RESULT.json` 是经原 SHA 校验的完整原生文件字节。公开日志中的私有宿主路径、SSH 配置别名、传输地址和邮箱已脱敏，属于派生文本；`COMPLETE_LOG_IDENTITIES_AND_FIRST_ERROR.json` 分别记录原件和派生件的长度、SHA256。`NATIVE_BUILD_AND_GATE_RECEIPTS.json` 同样明确为解析、重序列化和脱敏的派生表示，省略重复编码的字节载荷，不能冒充原始回执。

原始 native JSON 文本、完整原始日志、带版本固定的完整压缩分块及监督器原件均保存在私有原件目录。原 native 文本没有先经 JavaScript 数值解析再重写，因此大于 2^53 的整数指纹仍保留原始字符串中的精确值。回收过程有一个只读打包诊断 helper 在压缩完成后发生正则表达式错误，该错误也被保留；随后在本地独立重组并校验全部 gzip 分块，完整解压后扫描原日志，没有重跑原构建或测试。

前一研究快照的 285 PASS / 1 skipped 门仍只证明其原有源码范围。本轮已通过的四项 CLI 用例也不证明后续提交、普通 Agentd 全路径接线、模型语义质量、训练收益或原始递归 NDU 的联合优化效果。
