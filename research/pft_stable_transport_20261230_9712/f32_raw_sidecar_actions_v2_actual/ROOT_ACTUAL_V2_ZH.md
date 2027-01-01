# F32 raw sidecar V2：实际编译与十二组恢复控制通过

固定源码提交 `230c762cff2785ec4aef0d00e9c3635dbda9a136`，Actions run `53132102668`、job `164530764070`。实际终态 `completed_passed`，12 个父级控制通过、0 失败，另有 1 个按设计忽略的 child 入口，四个受控 SIGKILL 子进程全部得到归属明确的终态。模型、native、H 调用均为零。

## 已闭合的实现问题

V1 的编译错误来自 sparse checkout 遗漏原 HIA fixture。V2 保留同一 baseline、五份 Rust 候选、原完整 Cargo.lock 和实际 Rust 1.96.0，补入四个 fixture 目录的八件原文件。这次 locked fetch 与 offline build 均实际成功，随后运行唯一新控制 filter；旧 suite 没有重跑。

完整 F32 输出使用 201216 B 原始 sidecar。恢复逻辑区分文件不存在、只写入 65536 B、完整文件尚未提交、完整文件已经提交四种 crash 状态，并保留 producer_callbacks=0。完整字节留存、profile 形状匹配、原生数值验证、执行授权和模型采纳各自独立，原始输出里含非有限值并不由“字节留存成功”变成数值通过。

工作区与锁的三态结果在实际成功后均为 matched；原426853 B Cargo.lock SHA256 `e761f34c0388cfaad6f981e8a77acca463ac788bf435025399019792ed86dbc5` 不变。14 件 prepared 输入、22 件有效源输入与八件 HIA fixture 均在独立保存记录检查中吻合。

V2 只序列化一次权威回执。文件 63355 B，stdout 为 30 B BEGIN 标记、同一 63355 B JSON、28 B END 标记，共 63413 B；JSON 部分逐字完全一致。V1 的双编码差异和失败原件均保留。

## 原件与核验范围

独立审阅完成 2268 项保存记录核验：131 个外层 ZIP 成员、125 个内层 ZIP 成员的全部 CRC/SHA 与解包原件，130 项 seal、12 个 CASE/stdout/回执、十阶段 wait4、源码与 fixture 均一致。没有重新编译、重跑测试或导入产品源码。Root 再读取实际状态、锁与工作区 postcheck、控制计数和阶段成本，核对了结论范围。

外层原 artifact 为 59814966 B，SHA256 `8bb4e9c65a6af6e5e424dd1719c71ce7f54f64516efc64ac47fb00f1c250b7de`；其中包含完整编译测试 binary、全部原日志与输入输出。回执 SHA256 为 `19961c03560c3b10e792d6d49975608b9f1225ad2542524f7c23c8e9100fb9d5`。

归档保留一项边界：内层 ZIP 用 metadata 留存 symlink 的目标文本，外层 upload 按 seal 的 followed_upload_identity 保存其 4 B 目标内容。这不等于原 link inode 或文件系统拓扑原样重建。

## 实际成本

编译阶段完整 wait4 CPU 20.530256 秒、含 cleanup 的 wall 30.612147365 秒、peak RSS 509988 KiB。十二控制阶段完整 CPU 0.049491 秒、含 cleanup 的 wall 0.582049840 秒、peak RSS 15780 KiB。父进程至回执编码的 CPU 5.423918726 秒、包含所有阶段的 wall 57.972054862 秒、peak RSS 74900 KiB。完整十阶段分别保存在原回执，不能把包含关系的 wall 相加；checkout/upload 和完整网络重试成本未知。

本项闭合的是固定源码下的完整输出留存和进程崩溃恢复控制。断电持久性证明、真实模型 backend、生产 generation lease/CAS 和真实模型采纳仍需各自实现与执行证据，回执中的 power_loss_proof 与 real_model_owner_adoption 均为 false。后续主分支接线保持现有 Cell/Neuron 并发改动，继续做对应实际编译和控制。

来源：[固定源码提交](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/230c762cff2785ec4aef0d00e9c3635dbda9a136)、[实际 Actions run](https://github.com/TrillionniumFoundation/hepta-private-ci/actions/runs/53132102668)、原 `RUN_RECEIPT.json`、`PEER_ACTUAL_REVIEW_V2.json` 与本包完整原 artifact。
