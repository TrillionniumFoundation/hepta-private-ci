# Rust build-only v3：两项链接修复的独立窄审

结论：在本次固定源码/差分范围内，未见新的确定阻断。该结论不是编译或八项 Rust 测试已经通过。实际新 H、local ls-tree、Cargo、测试和最终真实流/进程收取仍须 Root 唯一执行；本审阅 0 H 作业、0 Git/Cargo、0 候选 import/AST/测试、0 安装。

## 固定范围与身份

完整读取 v3/source_v1 的 22 件 210,147 B，SOURCE_MANIFEST 为 2,745 B / d3d7313c8658159f8dabbd8af2b7d901655a3e9a553827b268bf5db31b36433b，SOURCE_FREEZE 为 12,694 B / db6c323e988540f9d6a8c98b72fb79de02637f19d170ed77835bbbff837d0832。另读四个精确父代码、四个逐字复用依赖；共 30 件 297,413 B 首末全文、SHA、版本均相等。完整路径见 READ_IDENTITIES。

BUILD_ONLY_DELTA.patch 的四份文件已用独立 JS 文本重构核对：19 hunk，+49/−43，与新完整源逐字相等。byte_inputs 2 hunk +2/−2；build 9 hunk +35/−29；run_stage 4 hunk +7/−9；owned_command 4 hunk +5/−3。prepare_cache、build_profile、CACHE_PLAN、TOOL_PLAN 与原 v2 逐字相同。没有执行任何被审代码或重新物化树。

## F1：固定 LICENSE 的 fd 关系

新的 CargoDisk 仅接受完整 relative cargo_home/git/checkouts/nucleo-425d994cd74b3654/4253de9/matcher/LICENSE。所有目录由固定根开始用 O_DIRECTORY|O_NOFOLLOW 和 dir_fd 逐级打开；这个分支只 lstat/readlink，未沿 symlink 打开 payload。其自然 metadata 必须等于已固定原探针、raw target 恰 ../LICENSE 且长度 10，读后 lstat 不变。

在 matcher 目录的当前 fd 下，ancestors[-1] 正是 checkout 目录 fd；该 fd 上名为 LICENSE 的目标必须是普通文件，完整 stamp 等于先前独立 read_file 得到的目标 metadata。未知链接、目录链接、特殊对象仍拒绝。目标原全文 SHA 与 Git blob、HEAD/ref、原 commit 原文身份分别由准入核；编译前的两条完整 NUL ls-tree 记录再绑定 commit/mode/blob/path。此步骤尚未实际执行，报告不预填通过。

完整样本须恰有这一个链接。live 扫描允许构建中消失的普通项并计数，但不宣称原子快照；closed 前后扫描要求目录/普通项 metadata 稳定。全部 old target、new target_v3、cargo_home 位于同一计量根。普通硬链接按名称计费，LICENSE link 本身另计 10 B；没有用链接关系豁免磁盘费用。

## F2：十对 owned pack 的有限例外

固定 CACHE_LINK_PAIRS 的十行给出二十个不同名称；primary 格式、固定五个 commit 和对应七位 checkout 名由原 CACHE_PLAN 再推导。primary 必须在原 copied 表，其 source 和 pin 也必须同一。每对两名 canonical 普通文件要求同完整 stamp、uid/gid=1000、mode0600、nlink=2；十对 inode 互异。

因此在被检查的自然文件身份时，两不同目录项恰耗尽该 inode 的两条硬链接；这不是任意“owned”字符串豁免。两名均完整读 SHA/打开身份、读后 lstat 与原 copied pin 相等，两次检查中的十组记录也必须相同。旧个人缓存每项仍以原 SHA/source_metadata 核验，其他 copied 项仍用原 single=True。

十份 unique payload 按声明文件长度相加为 77,310,790 B；每次多读 alias 同样多收费，两次新增 154,621,580 B，未移除旧读或提高原 8GiB/200000 read 帽。此次审阅只核这些源码和已保存计划，并未重新访问二十个实际 pack payload；实际自然 metadata/字节门留给新运行，旧失败保持失败。

## Owner、作用域和终态

owned_command 的启动、stream 消费、杀组、wait/ECHILD、group_absent、双 EOF 和 cleanup 原文保留；新增的 disk_measure 只显式替换本次编译/测试的采样回调，默认 owned_bytes 仍原样。单样本目录/entries/深度/打开数和最多 600 样本均有限，回调共享原540秒工作门；最后 strict 样本在580秒门内。它不是连续磁盘使用量上界或网络证明。

ROOT 仍指向 v2 成功物化树；SOURCE/BUILD_ROOT、输出/AUTH 和 target_v3 明确分开。run_stage 只接受 build，不导入 materialize/blob_sink。原10453树/manifest/工具链、原空 config 和个人输入前后门保留。新的授权同时消费旧 materialization H0、旧 build H1/两个错误及检查 H0；旧实际 H1不改成 H0。AUTH 中原检查 stdout 以完整 UTF-8 字符串绑定 SHA 后由 Python 解析，避免把 ns 整数转成 JS Number。

固定 real crate、锁定 offline Cargo 命令、唯一 lib/test 二进制和八个完整 test 名字/终态检查未改变。源码中的 planned=8 不能代替真实 stdout；旧 Python 40例也不覆盖 Rust 路径。没有修改 Cargo/BUILD/lock、安装依赖或另造 mock。

失败时 phase 不完成/后续 not_run 保留，final_error 不覆盖已存在 first_error；两次 owned cache/磁盘报告包括部分进度和 cleanup。PRE_RESULT/RESULT 读回后 stdout flush 仍查最终期限；晚期错误独立 FINALIZATION_FAILED 且返回1。Root 必须结合真实 H 和双 EOF判断，不能仅从较早 RESULT.passed 得出完成。

## 保留的范围边界

该窄审没有重新全文审核原 3.5MB 失败 RESULT、执行探针或复核原整个 materialized tree；新源对这些原件的固定 pin/字段门已读，Root此前独立完整收取的事实仍单列。实际缓存是否仍存在、工具是否可在预算内编译以及八例结果，均未在这里被提前证明。

没有要求扩大预算、改旧 source、替换原失败或新增一轮资格。新实际构建仅能由 Root 在正常发表并填写真实 AUTH 后启动一次。
