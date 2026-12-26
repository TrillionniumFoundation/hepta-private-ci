# CLI7：六个原测试、23 根及未来缓存前件的独立限定源码审查

## 结论与证据范围

限定范围未见新的确定源码阻断。候选仍是 source-only，不是 CLI6 已通过或当前可派发的证明。AUTH approved=false；inventory、repair、publication_commit 为 null，root_reviewed_success=false，必须先取得真实前件并由 Root 审核。live 原 cache 门仍须通过。

候选 index：3ffc6a0390324f6bd5f3b3ae8fadc3b8c4c1087c，11679 B，SHA256 d83b151d19c7a902ca8dbc4176ea91075f658425722111090aeeffa55b112c91；MF：1c0515938e687c2b796aed26307cf00a86ddd8ed。

本审首末完整读回 41 个不同 Git blob，共 677228 B/遍，全字节及 SHA 同。范围为三新 Python、必要父源和未变支持源、两份精确差分、全部必要 freeze/map/AUTH/request/budget/plan、原 CLI6 v6 的完整 RESULT/compiler/MF/Root review，以及实际 inventory 生产源码。没有重读旧 v16 整份 4.7 MB RESULT、所有 Rust 代码或全历史。没有 Python/AST/import、模型、Cargo、tests、H、host 或 ref 写入。

## 精确差分和物化闭合

REVISION_07.patch 四文件 19 hunks +149/−20：run_native35 10/+128/−11，disk 7/+19/−7，native_cli6 与 TEST_PLAN 各 1/+1/−1。METADATA_07.patch 六文件 21 hunks +449/−322。每个 context/removal 在旧坐标逐字匹配，正向和反向都完全恢复目标，没有 fuzz。

install/tests/proc/SOURCE_TARGET_MAP/SOURCE_CANDIDATES/owned_command 六件 pin 与父索引同。十 payload 186833 B + freeze8016 B=11 native194849 B；五件新/改变、六件复用。全部 blob/bytes/SHA、目的路径和 freeze/map/index 相合。

原22静态外源 pin 保留；新增 v6 RESULT、两 compiler 和 MF 共179241 B，现26件17540184 B。unit29四实际文件与未来两 recovery 文档单列。AUTH.paths、入口常量、freeze.roots、request cwd/entry/authority/output 全同。STATIC_CHECKS.json 记录45项纯文本/JSON接线核对，不是45个候选执行测试。

## 原六例、产物和进程安排

native_cli6.py 仅短根 v1→v2；TEST_PLAN.groups 与父完整结构相同。两个CLI组各3名、skip为空、原断言与请求期待值不变。main 第一门仅接受 cli6，创建输出前即拒绝其它阶段。沿用驱动中的 unit29 Cargo/install 分支不可由本候选运行；AUTH Cargo_allowed/source_overlay_allowed 均 false。

先两次完整三名 inventory，再六次独立 --exact、--test-threads=1、--color never、--format pretty 进程。每次 list 必须精确原三名，单例必须指定完整名字和1 passed/0 failed/0 ignored；不允许空过滤充数。原六个完整过滤名逐字存于 STATIC_CHECKS.json。八条 Owner 命令顺序由 plan、cli.expected_commands 与最终 OBSERVED 一致性门核定。

两个组各共享180秒 deadline，所有命令受统一540秒work；不是每例重置180秒。list各10秒、每流1MiB。每次真实stdout观测更新通过名字，失败前已通过项保留；最终 passed_cases 从所有 group.passed_names 汇总。

实际unit29的29成功RESULT、完整树、两compiler快照与各命令close为前件。原三lib-test产物、固定286754152 B CLI SHA均全hash首末核。源码中真实CognitiveTestHost调用编译进来的run_app_server；CLI路径是Arg0DispatchPaths的实际依赖，不能从--version或旧artifact身份推定六个AppServer测试已通过。

## 23根与短TMPDIR

集合为1 old-assets+19 retained+3 active=23。新增retained仅旧短根v1，保存身份 [66306,47633450,16832,1000,1000]；当前strict还须1目录/0条目/0普通字节，首次metadata建立本轮epoch后保持。新测试仅用create-only短根v2、0700、实际用户及同计量filesystem。

原三active、aggregate20GiB/active12GiB、fresh F≥(L−A)+2GiB、1秒cheap-free/10秒full-scan、4096/600次数帽保持。2GiB不构成外部writer、metadata或采样延迟上界，也不是独占free预约。

活动非strict扫描仅原三种精确Unix socket路径：.tmp加6个ASCII字母数字，固定ctl/app key或cognitive-authority.sock；须UID1000/nlink1/size0。strict不允许socket。准入、进程间和收尾新短根必须空；不存在用unlink/rmtree删活跃socket的通过路径。旧短根只读保留。原历史group_absent=false与cwd unknown覆盖边界不改。

## 原v6失败与未来恢复门

已完整读原v6实际，新增helper逐字核：first_error=single_new_cache_file、passed=false/0cases、0Cargo/Owner、commands=[]；admission incomplete，其余not_run；source/input首末同；唯一cleanup为owned_cache_after/new_cache_first_pass_complete。cache首项仅3文件266708 B且incomplete，末项空/incomplete；原短根created_empty/final_empty两观测完整无残留。compiler两个保存字段同一64682 B全文blob，MF相合。后来的nlink不回填原失败未记录的文件，v5/v6失败分列保留。

cache_recovery要求精确四字段、Root reviewed=true、固定40位publication；两文档是不同只读绝对路径，位于SOURCE/OUTPUT/TREE/CACHE/新旧短根之外。各完整bytes/SHA/metadata和closed exit0/complete/durable/terminal/fullEOF H绑定并首末复核。

inventory机器门已与完整生产源14a84056979ffb039270f92d8e8e6b1918657e9c对接：schema/投影一致，2268 primary+10 alias，2278唯一路径，420819082 B；每项expected/actual pin相同，stable/pin_matches/final_metadata_equal真，集合无少多重复。inventory_complete只表示全量读成；cache_original_gate_passes_now/fixed_pair_integrity_now独立保存。

repair未来schema未捏造：runner绑定完整原件与closed H，语义成功依赖Root独立审阅和授权。这是显式信任前件，不是自动证明任意repair JSON正确。其后原inputs.cache_snapshot的完整内容、单链接/alias门，当前树/compiler/artifact门全部仍须通过。runner不执行修复。

两新文档≤8MiB各，两遍最多33554432 B；加v6四文件两遍358482 B，新明示读取上限33912914 B。原件不整段重复嵌入RESULT。原8GiB/200000 reads、1GiB writes、8MiB metadata、1GiB/256输出帽与父相同；不是所有child物理IO上界或成功保证。

## 收尾与保留限制

原Owner一次启动及kill/drain/wait/ECHILD/EOF链全文不变。source/input、compiler、cache、当前完整树、原四artifact backup、新产物和disk首末门保留。正常输出8×5+2compiler+RESULT+MF=44件；output walk onerror传播，RESULT冻结为JSON-compatible snapshot并核原字节/解析值。

晚于RESULT写出的inventory/disk失败仍可能走原FINALIZATION_FAILED/H非零路径。因此实际验收必须联合最终H、完整MF/RESULT及失败文件，不能只读先前RESULT.passed。未来恢复实际、当前环境与六项真实执行未由本次静审关闭；Native26的CLI成功前件也仍不能填写。
