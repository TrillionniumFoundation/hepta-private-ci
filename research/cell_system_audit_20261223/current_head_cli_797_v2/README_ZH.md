# 固定 797 源码的真实 CLI / App Server 资格记录

## 已完成的范围

原始源码提交为 `79744739890e7f8c48455d95602b6e18e09a2fe1`，树为 `ebd80d1ddd2f0b4f5bc0548101ce7910c81252bf`。本目录保留该版本的独立干净构建和三个真实 App Server 集成场景。后续 CJ05 提交 470 没有借用这里的结果宣称整仓通过。

- 干净、locked、默认 dev CLI 构建成功；命令时间 383.698139530 秒。
- 原始普通 CLI 为 1,278,520,440 字节；SHA-256 为 `373c542857cb4ea5d7b374349fc7d1da2ada08720a106fec23ee3a30c21c53aa`。
- 两个 smoke 命令和三个集成场景通过；Nextest 3.297 秒，含编译的 just 命令 258.481451313 秒；零跳过、零重试。
- 三个场景分别覆盖真实驱动的删失证据及取消恢复、先持久化再观察且冷恢复不再提交、冷历史保留原 ACK 而不虚构关系准入。
- 实际测试进程通过两个显式 CLI 路径变量绑定同一个封存可执行文件；原始前后身份一致。

定向场景中的 provider、任务和观察者仍是明确的测试夹具。该记录不建立 Windows、默认生产 provider、学习收益、Synapse 或 RSI 结论。锁内 Matrix 为 0.20.1，但原构建没有 `matrix_sdk` compiler artifact，因此不声称实际链接了 Matrix。

## 原始证据和复原

`raw-parts/part-000.bin` 至 `part-016.bin` 按索引拼接为 `CURRENT_HEAD_CLI_PUBLICATION_WITHOUT_ELF_V2.tar.gz`。总长 8,486,598 字节，SHA-256 `dd725d5df5742630f643a1227fd721b3d64c21935cb6c6b8c7a59dd2e1140fcc`。各片精确长度、偏移及身份见 `PARTS_MANIFEST_V2.json`。

213 个发布包成员等于完整原包 209 成员去掉巨大 ELF，再加五个归档说明/回执文件。全部原始构建、测试、工具、源码状态、命令流及首次准备失败均保留。分片只改变传输形式，没有改变原归档内容。

包含 ELF 的完整原包仍在 ROG：

`/home/qian-qi/hepta-cell-fcf2-current-cli-20261223-v1/delivery/CURRENT_HEAD_CLI_EVIDENCE_V2.tar.gz`

其大小 338,982,283 字节，209 个成员，SHA-256 `031be7732663d66223b51d6e4ca2130642a33c28674061fc3efe90b8f326eb7e`。封存 CLI 位于同目录的 `bin/codex`。Git 仅保存不含 ELF 的原证据子包，避免重复提交 1.28 GB 的编译产物。

## 独立根审阅

根审阅首先直接阅读十个结果/命令记录和完整原始 stderr，逐项核实三个 PASS 名称、原始汇总和同一 ELF。随后只读取已有归档，校验 209 原成员、213 发布成员、29 原始命令流回执、九份原始源码快照和全部 17 分片；源码快照各含 10,866 个实体文件及 7,596 个 sparse 缺席路径。

这些是对当时保存的源码快照的检查，不是一次新建源码或新测试。独立归档复核没有执行项目代码、编译、测试、HIA 或模型。

`ROOT_REVIEW_V2.json` 为原始成功报告；`ROOT_ARTIFACT_CHECK_V2.py` 和 request 为实际复核器及固定输入。复核 job `1a2a427db2f-d253-14e16` 的 authoritative exit 为 0。首次长 argv 的辅助复核 job `1a2a42254df-d253-14d96` 返回 launch_unknown，同 key 核对没有重启；该未知结果原样记录在 `ROOT_OUTER_RECEIPTS_V2.json`，没有改写为成功或科学执行失败。

## 保留的首次准备失败

V1 准备脚本错误地要求 workspace rustix 包含 fs/time，而实际 workspace 是 net、Agentd 是 fs/time，因而在任何新构建或测试前停止。V2 修正了准备检查并复用了原 metadata，在同一干净源码下完成资格。原 V1 失败日志和回执均在原包中。

这里的三项通过只覆盖固定 Linux 场景；其他版本、平台和系统性收益需各自的实际证据。
