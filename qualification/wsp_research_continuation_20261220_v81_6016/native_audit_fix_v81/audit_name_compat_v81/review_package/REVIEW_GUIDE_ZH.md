# V81：三个已注册名称的独立审计兼容资格

本包仅申请独立源码暂存与离线构建。V80 原控制器 `1a29c3738f3-d253-7f70` 的失败、原参数请求和原工件范围保持原样。本包不申请重放该请求，也不启动 MCP server 或调用原生参数工具。

## 最小源码变化

固定 base commit 为 `588f31d4501e3f6b0a4aaa7e32ff57cd0beee0f1`，tree 为 `4296da4b33b9e0b3c737d1c643cb73d63908d549`。V77 已通过资格的十个 cohort overlay、Cargo.lock、84 件编译期外部输入与 sparse 范围逐字保持。V77 的 12 个参数事务单元用例已有实际结果，本次不再执行。

生产行为只改变 `request_audit::valid_tool`：原非空、长度不超过 64、小写 ASCII 或下划线规则完整保留，额外允许恰好三个已经注册的 `weight_cohort3072_{patch,restore,status}_v1` 名称。所有其他含数字名称继续拒绝。串行 begin、批量 begin/prepare 与保留记录读取共用此函数。

`request_audit.rs` 和 `request_audit_batch.rs` 分别多一个 `cfg(all(test, unix))` 测试模块引用；两个新测试文件合计六项。批量模块原生产代码逐字保留。正常审计 begin、锁、fsync、archive/hot 发布、完成写入都未被替代。

| 新测试组 | 实际待验行为 |
|---|---|
| 串行三名称 | 每个名称正常 begin，读取原 unknown/accepted，正常完成，再读取 archive 的 completed |
| 串行未知名称 | 未知数字名称、变体、空串、长度/字符越界在磁盘 admission 之前拒绝；旧语法边界保留 |
| 串行不可写 | 三个名称在独立 0500 临时根均拒绝，无部分审计创建 |
| Coordinator 三名称 | 正式协调器和正式文件同步/完成流程完成相同三名称 round trip |
| Coordinator 未知名称 | 未注册数字名称在磁盘 admission 前拒绝 |
| Coordinator 不可写 | 三名称均无法越过临时不可写审计根 |

权限测试只使用本测试创建的临时目录；结束前恢复为 0700 便于清理。构建器要求现有非 root operator。没有故障、进程崩溃、锁损坏或人为 fsync 错误注入。

## 冻结执行请求

新隔离根为 `/tmp/wsp0b80-runtime-admission-20261221-v1/cohort3072_audit_name_wsp601614_v81`。源码 stage 为 create-only，先核对原配置 SHA，再逐文件写入并完整读回 17 个 ZIP 成员。ZIP 共 121899 字节，SHA256 为 `17cba611e4b1d908fe676f959e22563224524fa640c3b2130a316d315f067678`。

- `SOURCE_STAGE_REQUEST.json`：desktop，现有 `/usr/bin/python3 -B -`，固定 stdin，100% CPU、256 MiB、120 秒、nice 15；新 key `wsp601614-cohort3072-audit-name-source-stage-v81-v1`。
- `BUILD_REQUEST.json`：desktop，`/usr/bin/python3 -B` 加固定新 driver 与协议 SHA，200% CPU、8 GiB、3900 秒、nice 15；新 key `wsp601614-cohort3072-audit-name-build-v81-v1`。

构建协议为 32119 字节，SHA256 `2a3b122a30029df2fdb68d9b0a6425e02589c073f1aa3072f330d6943587d762`。构建器核旧失败结果、V77 正常构建结果、V80 原生失败结果，固定编译器版本、15 个 base pins、14 个 overlays 和 84 个 include 输入。它在新 checkout、新 target 中使用 Cargo `--locked --offline --jobs 2`，只按六个精确名字计数成功，然后构建一个独立 binary 副本。缺缓存或任何异常都是该独立构建的真实失败，不触发在线依赖下载或自动重试。

本地只做了源派生、Python AST 解析、ZIP/嵌入内容/请求 stdin 逐字核对，以及 manifest 31 件原字复核。没有执行新增 Rust 单元测试、Cargo 构建或任何模型计算。

## 审阅材料与后继

先读两个 audit diff 与四个 Rust 候选源，再读 `BUILD_DRIVER_FROM_V77.diff`、完整 driver、协议 diff、stager 控制逻辑和两份具体请求。`READY_FOR_ROOT_REVIEW.json` 绑定 31 件冻结原件；后补指南与原失败诊断通过独立 supplement 绑定，不改写原冻结文件。

正常 stage 成功并读回一致后才进入一次正常构建。未知状态只读取原 controller，不新建替代请求。即使六个审计用例和 binary 构建全部成功，也只证明独立软件资格；完整 3072 实际候选 patch/status/逆工件生命周期需重新冻结单独请求供审阅。实际父权重预算、行为质量与 HIA owner 证明仍保持各自状态，不由这项审计修复代替。
