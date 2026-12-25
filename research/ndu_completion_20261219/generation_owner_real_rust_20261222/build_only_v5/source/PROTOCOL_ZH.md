# Build-only v5：固定 owned 快照与同运行稳定性

## 固定入口

源根 /home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5/source_v1，新 BUILD_ROOT=/home/qian-qi/.cache/ndu-generation-owner-rust-build-282018167c22-v5。byte_inputs.ROOT 仍为原 v2；checkout_v1、execution_assets_v1/cargo_home、所有旧失败输出和 targets 保留。只创建 v5/build_run_v1、transport 和 owned target_v5。run_stage 只接受 build，不能 materialize。Root 完成审阅/正常发表/填 actual AUTH 后唯一派发；模板不得派发。

原真实 cargo/lib/锁文件、Rust1.96.0、CC/AR/linker、八个 owner 语义用例、过滤器与 8 passed gate 均保持。旧 Python40 不能代替编译或 Rust 测试。

## 1278 原件及两遍 owned metadata

check_owned_snapshot 恰两遍。当前输入为原成功物化 RESULT 绑定的同一 CACHE_MANIFEST。每项都读 owned CACHE/relative 的完整正文，核原 bytes/SHA；普通文件仍 canonical/regular/nlink1 和单次 fd/path 稳定。原个人路径和 materialization metadata 只保存历史，不调用 read_file(row["source"])。

每项 attempt 在读前保存；已正常返回的 pin/metadata 在任何业务比较前保存。十对 pack 的 primary/alias 各自尝试/返回也分开保存；部分失败的实际 IO 保留。第一遍全部1278、十对及配置门完成才标 complete。第二遍用这份第一遍 owned metadata，必须原字节和同运行 metadata 都相等；不能重设。第一遍失败时末遍保留 cache_first_pass_must_be_complete，不补齐或跳过。第三遍拒绝。

原 pairs 目录/commit/名称/pin 关系不变。十对仍同一个 owned inode、恰 nlink2、uid1000/gid1000/mode0600；两名称完整 SHA 及读前后 metadata 均核，其余 owned 项不放宽链接。LICENSE 仍唯一 raw ../LICENSE，固定 nucleo commit 两 mode/blob、目标完整 SHA 和自然 metadata 保留。原 CargoDisk 不改，不跟随新增链接。

personal_current_read_attempted 永远明确 false，personal_current_observation=null，只描述个人缓存正文；原 ancestor Cargo 配置的 metadata-only 拒绝门继续存在，不声称完全不触碰任何个人祖先路径元数据。历史费用不会归零。

## 有限配置门

CONFIG_CLOSURE.json 固定12个存在文件的完整 SHA/大小与29个缺省路径。scope 由原五 Git id/commit、固定 CACHE 和 TREE 重建；不允许计划追加任意路径。两个 Cargo 项目 config 与十个 Git config 每遍完整读取并核字节，第二遍还比第一遍 metadata。精确字节固定了无 include、无外部 source replacement 和 owned checkout 的 file origin；不另造宽松配置解释器。

29个位置逐个从 / 开始 lstat 路径组件，遇到第一个真实 FileNotFoundError 才记 absent；任何已存在目标、途中非目录或 symlink 立即拒绝，不删除、不修复。全部路径理论至多349次 lstat/遍，源码帽1024；当前已访问数量及 first_missing_component 保存。父目录可能在编译时增加普通文件，所以缺省门不把父目录 mtime 当跨运行锁；两次都要求目标 absent，配置正文门仍严格首末一致。此观察与原元数据采样均不是并发互斥锁。

原无外部 ancestor Cargo config、empty_git_config、白名单 env、CARGO_HOME owned、--locked --offline、GIT_NO_LAZY_FETCH 保持。没有继承 HOME/CARGO_* 或 wrapper。原四个未物化档案不预填可用；若实际需要则正常失败，不重新读个人 cache、复制或联网。

## 失败谱系

旧完整 v3 RESULT 槽一换一为完整 v4 RESULT，expected51外部项只替换这一件。强制原 v4 H/job/digest/request、H1、五 not_run、首遍49/48/10及未返回 fiat 观察、28 drift、末遍0/0/0/未完首遍、10453 source tree 首末相同。消费 v4.lineage 中原 v3 H/pin/完整 partial work；继续逐字段核 v2失败H/receipt/probe和成功物化H0。原925B compile receipt仍完整读。

v3完整原件本轮不重复读，其原 pin/H/成本由已固定全文 v4 的 lineage 保存；不把旧成功/失败换名。v4完整 IO、IO_before_result、wall 和 partial observations 加入 missing_cache_work，v3保留 cache_failure_work。本轮实际IO单列。

## 原资源与收尾

原外H600s、工作540s/最终580s、4GiB/CPU200不变。整个 ASSETS（缓存、全部旧targets、新target_v5）仍2GiB采样和最终strict门；不能只算新目录。bootstrap64calls/4MiB、read8GiB/200000calls、write1GiB、metadata32MiB、原source tree12000/128MiB不变。BUDGET_DELTA 明确完整 owned 子账、删除的个人读取需求、新配置/lineage开销；不把计划值冒充实际性能。

PRE_RESULT/RESULT完整回读、stdout flush后deadline、原group/EOF/cleanup、第一错误与最终错误分列、晚期失败最终非零均保持。不得删除旧target来达预算，不重试未知/失败命令，不安装，不换真实crate或修改 Cargo/BUILD。

## 有限静态预期（未执行新测试）

- owned原pin不符：即刻失败并保留已返回观察；个人原路径是否存在不参与该项。
- owned原pin相同而本轮第二次metadata变：失败，不重设首遍。
- 配置被改、额外目标存在、途中symlink：失败，不尝试修复或忽略。
- 第一遍部分失败：末遍不补齐 baseline，首错保持。
- 原十对/唯一LICENSE/全磁盘门失败：保持失败。
- 依赖解析/编译/八例/收尾任一失败：真实非零，未运行阶段保留 not_run。

当前只有源及原生字节观察；0候选执行、0H、0Git、0安装。Root 唯一审核、发布与派发。
