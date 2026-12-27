# HIA owned 入口的目录与路由兼容修订 V86 v4

本包仅冻结源码，尚未暂存到设备、编译、启动 runtime、执行 HIA 或权重事务。原三个构建及其成本保留；fixture_v3 的 13 项通过不是实际链路完成。

## 真实目录差异

已安装 x230 worker 的原目录为 226542 字节，SHA-256 `61325aadc2fa6740c84037227c9410f5e299267d908cfbbd0be6b05eedfbfbf8`。完整 file_info、四个 version-bound binary-read 响应及原字均在本目录。v3 实际默认目录为 451039 字节，SHA-256 `6b6800f9033d8f1e54438b241be86f747f9cb2597258a14fbc478f0eec5b5e18`。既有精确 catalog 检查会拒绝该差异，不能以改配置摘要替代兼容实现。

拟用七个工具中，hia_artifact、hia_context、hia_read 条目完全相等。hia_candidate 输入增加 workspace format；hia_verify 输出扩展；hia_emit 输入和输出增加 profile 分支；hia_evaluate 输出增加 selfhost/scalar-call profile。完整 34 处 JSON-pointer 差异含新旧值，见 USED_ENTRY_COMPLETE_STRUCTURAL_DIFF.json 与 entry_diffs/ 七份完整差异。新目录另有 hia_slot_status，旧目录没有。这里不称两个版本可互换。

## 实现范围

增加显式构建选项 HEPTA_HIA_BUILD_CONTRACT_PROFILE=legacy61325-owned-v1，选择旧 catalog 全字节、旧 11 工具，并检查长度及完整 SHA。默认/c703 原目录和原选项行为保留。

新选项只接受原 worker 的十个 profile 字段：host、python_executable、working_directory、state_root、artifact_roots、worker_sha256、backend_sha256、catalog_sha256、timeout_seconds、memory_max_bytes。扩展字段和 terminal release profile 拒绝；既有路径、host 权限、预算和精确目录检查保持。该新分支也拒绝其他目录的 retained owner，避免把 11-tool 集合作为后来 12-tool 的解析合同。没有修改实际 worker、配置、registry、lease 或旧 owner。

路由仅增加 runtime-local 精确名称 hia_evaluate_owned。共同 helper 接入 call_tool 可见性、list_tools 可见性、冻结 schema 保留三个位置。worker 禁用时仍隐藏全部 HIA 工具，未知 HIA 名称拒绝。owned 入口继续使用正常 hia_evaluate wire schema，不给 worker catalog 添加假工具。

## 有限构建资格

计划原 13 项加 5 项新用例：真实生成 router metadata/schema；禁用 worker 和未知名称；已安装目录字节/能力/foreign retained 拒绝；原六个完成 domain pair 的输入/输出验证；未来 profile 字段拒绝。历史 pair 来自此前已完成的 context、candidate、admission、emit、encoding、evaluate 原 stdout，只读夹具，不触发新 HIA。

30 件 overlay 中原 24 件保留 22 件原字；server/provider 改动，新增 build/contract 显式分支、两个 JSON 与两份 tests。ZIP 恰好 33 成员，原 2 MiB 总解压与 1 MiB 单件界保持。Cargo.lock、固定 commit/tree、84 件编译期输入、sparse 选择不变。额外核默认/c703 catalog 原字。

build_review/BUILD_REQUEST.json 固定 desktop、2 CPU、8 GiB、3900 秒、nice 15；Cargo locked/offline，不写旧 target cache、不安装。六组精确核 18 名称，成功只生成独立 qualified binary。首轮 E0603 失败、visibility_v2 的 9 通过/1 fixture 拒绝、fixture_v3 的 13/13 和 490.753 秒都保留。新构建结果另记。

## 后继实际边界

通过本包仍仅是软件资格。后继需新 desktop/Linux controller、新 x230 私有 state、同一会话正常 evaluate_owned 和 join；不得复制旧 Mac owner、拼接旧 evaluation 或构造 selected lease。首轮只映射 1 个 F32 字，不能以拆分绕过 512-case 上限或称完成 3072 字链路。

一字子集固定 UNQUALIFIED_PARTIAL_EDIT / NO_SCIENTIFIC_EVALUATION。完整 analytic 候选只提供规划来源；其残差、有效父矩阵范数或质量不能冒充子集实测。完整原字逆工件不等于生产采用或 NDU 改进。

此前 workspace 写满产生的 0 字节 RPC 前缀保留失败记录，并已从同一次读取的缓存原字恢复；没有重复远端读取。新源码和请求都使用持久 workspace。
