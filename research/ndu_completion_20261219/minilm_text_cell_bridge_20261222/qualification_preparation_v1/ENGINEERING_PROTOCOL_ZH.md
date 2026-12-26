# MiniLM 原 13 项资格：复制准备与原件接线

## 结果与范围

资格源已发表：88efb86ad5a66961904284e8575854c36fdf418c，目录 research/ndu_completion_20261219/minilm_text_cell_bridge_20261222/qualification_observer_v4/。本包只把该固定 21 源、10505-file checkout、2268-file 独立 cache、原 profile 和实际 observer 的四字段 binding 投影复制到资格原指定路径。原科学、Owner、所有资格断言与预算不变。

本 preparation 不启动 Cargo、Owner、模型、训练、网络或安装。写前对 13 个 flat Python 加 4 个新增 workspace Python 做 builtin compile-only，丢弃 code object，不执行资格。该 compile 本身尚未实际运行；本交付只完成源码审查。

原 Agentd 整轮构建仍失败、0 测试；只有此前实际完成的准备阶段提供了文件来源。当前源树/cache 是否还存在及未变，不由历史结果推定。本入口先全文核 10492 原源码与 2268 cache、再复制、最后重新全文核原件与新件。

## 固定路径与写入

准备根 /home/qian-qi/.cache/ndu-mm384-preparation-282018-v1：14 源在 source_v1，Root 批准 CONFIG 在根下，唯一新 run_v1 保存本次原件。该 run_v1 必须在执行前不存在。

资格根 /home/qian-qi/.cache/ndu-mm384-282018-v2：

| 新成员 | 数量 | 内容 |
|---|---:|---|
| source_v1 | 21 | 原资格源及 freeze 全字节 |
| checkout_v1 | 10505 | 10488 同字、4 替换、13 新件 |
| cargo_home | 2268 | 原 cache 主名字复制为独立单链接 |
| COMPILER_PROFILE.actual.json | 1 | 原始 64682 B 文本 |
| NUMERIC_BINDING.actual.json | 1 | 实际 observer 四字段投影 |

总 12796 成员、456572833 logical bytes；唯一原 LICENSE 是 7 字节链接目标 COPYING，其余 12795 普通文件。旧根可以不存在或有不冲突旧顶层项：最多 128 项，首末逐项 identity 相等。五个新成员必须全不存在；文件 create-only，普通复制/flat 输出显式 O_EXCL/O_NOFOLLOW；17 件 overlay 沿原 Path.open('xb') 的 O_EXCL 创建语义拒绝现存路径（包括 symlink）。父路径 canonical，完整 readback/fsync。

build_run_v1、integration_run_v1、AUTH_build_v1.json、AUTH_integration_v1.json 全程必须不存在。本准备不提前建立它们。旧 tree/cache、安装、observer、失败记录不写；首错保留前缀，无自动重试、删除、覆盖或回滚。

旧输入树的目录集合、模式和唯一内部 LICENSE 链接都严格核验。cache 只有固定 10 对原 pack alias 可为 nlink2，且 alias/primary 完整 pin 和 metadata 相同；复制到新 cache 时不创建硬链接。原文件首末严格相等，但不声称排除了全机未观测 writer。

## 编译器原 profile

原 blob 8c7f4da8adaa96cbeb077fd1829dbabfa06c0f05，64682 B / 76838ac4a887583ed26d785d22e16ccd753a23a59ba40fd8c6b860de63116ee4，来自 /home/qian-qi/.cache/ndu-worker-compiler-profile-diagnostic-282018167c22-v1/diagnostic_run_v1/CURRENT_PROFILE_1.json。直接复制原字，不把 18 位纳秒 metadata 经 JavaScript Number 重序列化。

原 TOOL_PLAN 的 97 路径与 profile rows 全等，97 对象 637943421 B，toolchain=/home/qian-qi/.rustup/toolchains/1.96.0-x86_64-unknown-linux-gnu。研究源与输出路径变更不会自动改变这些工具链文件，因此不另做 profile H。

prepare 只核固定文本与 declared toolchain/target/scope/集合；current_compiler_profile_observed=false。真正 build/integration 仍由原 build_profile.py 首末全量 snapshot 97 路径并严格比较。若漂移就失败，不静默刷新 baseline、不重派终态。这不是省略原 currentness 门。

## 原 cache 的 null 长度

原 CACHE_PLAN 2268 项：1283 已知长度合计 159400052 B、985 bytes=null，所有 SHA 已固定，总额 343508292。原 guard 明确允许 null 在运行时测量，并核总额；这不是原计划缺陷。先前把已知长度和与总额对比而报告冲突的判断已撤回。

新 CACHE_LENGTHS.actual.json 只为复制预算补全长度，来源 4f9d3ab5a93027bcc8c20094d8726b2d13cd2ba8 的 PREPARATION blob d4e6e5bea48c387c2b09d04c2da53a7b18ec0190，3784185 B / 449e1ccd15ec0220ca08776ba4b352aa8fadac9fa06d77f5e89f76aca0a20df2。2268 SHA、1283 原已知长度全部相同，985 补长，总额仍 343508292。原 CACHE_PLAN 与资格守卫不动。prepared=true 不改变该历史 whole_build_passed=false；当前复制仍全文实测。

## observer 的已知实际与未知资格

完整 observer actual 已接受并发表 40511cb32d802a6a75a6e167335cfbb5f6286c4b；原 H 1a2b3bc5af2-d253-32eeb / 8c688d6133564635eb2e34ea0c60c11c4600956fd88c55a84c0c467a89e85c68，H0/完整/持久/终态/双 EOF。构造一次、forward0，不能算数值资格。

候选原件 39139 B / af16ca2bc6ee75eabe8de815427666460d17f6780139ffe3d583a12245641c25 在 prepare 首末全文不变。派生 NUMERIC_BINDING 只填 actual=true、runtime.actual=true、observation_H=真实接受 H、observation_record_pin=原 parent RESULT pin。其余 JSON 逐结构相等；actual 只表示实际观察目录，不表示 forward 已通过。

原 integration 仍会核完整 observer 来源/Owner/父子 epoch，并在真正四 forward 前后核加载目录。prepare 不重复构造、不替代这些门。

## Root 执行顺序

1. Root 发布本包，把实际 preparation publication 填 CONFIG，批准的仅是固定复制；qualification publication 已绑定真实 88efb86a…。原完整 CONFIG SHA 填 REQUEST。
2. Root create-only 准备 14 源和 CONFIG；唯一 H 执行本复制器。全部 actual 槽当前仍 null。
3. Root 必须接受 H0、最终 passed summary、无 first/late/cleanup error、完整 MF 与两输出原件、全部首末门；不是只看中途 RESULT。
4. 之后才填 AUTH_build 的 materialization_complete=true 和其他批准字段，首次创建该 AUTH。现 proposed 的 approved/source_review_complete/materialization_complete 均 false，actual_H=null。原 build11 仍只有一 Cargo、两 list、八 exact。
5. 等 build 实际通过并保全 lib-test、全部 Owner 闭合后，再填 integration accepted_build/expiry/approval，首次创建其 AUTH；两 Owner 对应四-forward Python 与一个真实 Cell exact。accepted_build、新 actual_H 目前 null。

本包不串联自动执行后续阶段。原“13”是 8 纯 Rust + 4 forward + 1 Cell 用例，恰好也对应另外分组的 build11/integration2 命令数。构造成功和 uppercase fixture 均不代表语义训练；真实两输出学习方案另交，不更改本资格。

## 预算与收尾

H600/work510/final570，1 GiB/CPU100；read3GiB/200000 calls，write512MiB；正常 read 2491988524 B/128858 calls，write 上界 506904481 B，包含三份各16MiB输出预留及 readback。短读仍扣实际 calls，该正常估算不是所有故障路径一定完成的保证。

正常显式文件最多并持2 FD；这不是 RLIMIT，也不保证 close 失败后 FD 立即消失。异常记录首错或 cleanup，最终进程关闭。OS loader 隐式读、物理块/能耗/费用不混入应用计数。开始与收尾各核 free≥12GiB，没有连续采样或独占free保证；原资格 active12GiB/aggregate20GiB 等门不动。

输出 PREPARATION、RESULT、最后 MF 都 create-only/全文读回/fsync。RESULT 后仍可能发生输出错误，因此最终 summary+H0+MF 是联合接受条件；晚错不得覆写已发布原件来伪造成功。失败保留已写前缀，不自动继续。

## 源级验证

prepare_minilm 父 3d5c59ff26debd266773e419693df146b5706cdc，9 hunks +79/−36 正反字节精确。prepare_start 是新薄入口。原 d8fc peer 范围不自动扩为本准备器通过。已做 pure JS 完整字节/pin/集合/预算/patch核查，未运行候选/宿主/模型/编译/普通 ref。新准备、build、integration 结果均待 Root 实际执行。
