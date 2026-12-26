# Agentd 在同一候选上接通宿主选择、预测与分区读取

**宿主现在可显式要求从已提交的 Cell 生成启动决策。** 保持普通提供方原有默认行为。已验证的入口以受控提供方和原生预测为主，自动采用仍关闭。两条路径都到达了动作准备。公开分区任务才真正读取了所选记录。多代改进器优势与普通用户任务的独立 B、C 评价仍待证实。

[源码身份](forecast_join_source.json) · [联合回执](forecast_join.json) · [分区逐笔核验器](forecast_join_review.py) · [下一项判据](JOINT_READ_PLAN.md)

## 为何选这组代码

[先前全分支清单](DEC26_TEXT.md)中七处指定声明已能在同一版本找到，加上预测读取条件后没有匹配。按共同祖先 [8ff72549](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/8ff72549f6972c29fa4466e1b77be918ad353b83) 对照 [来源 68d5180b](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68d5180bbc9602e38489528eb76b3cc565b6a800)，只接入关联的 Agentd 模块。保持当前候选的时间、记忆信用、学习与 NDU 改动。对照了构建时的原始 188 条 Agentd 路径。涉及 49 个新增、9 个修改文件，50 份与来源对象相同，其余 8 份单列。本阶段不改变依赖、协议、命令行或模型服务配置。

| 位置 | 保留的责任与新增行为 |
|---|---|
| [宿主入口](../../codex-rs/hepta-agentd/src/state.rs) | 保持已持久化 RunStart 的认证、当前代和使用前检查。传给后续策略的请求来自实际准备结果 |
| [提供方](../../codex-rs/hepta-agentd/src/intelligence_ingress.rs) | 默认 Supplied。选择 CommittedCell 后拒绝同时指定直觉产品，要求所有作用域的 agent、run、principal 匹配。打开所有者或评估端口失败即退出 |
| [准备器](../../codex-rs/hepta-agentd/src/intelligence_product_runner.rs) | 保留原接口，增加由已提交读集驱动的准备。第一版失去旧接口引发 E0599，已修复 |
| [行为测试](../../codex-rs/hepta-agentd/src/intelligence_host_path_tests.rs) | 原有代次与围栏用例经过新入口。分测原路径、缺所有者、其他 agent 和评估端口错误。成功路径有显式测试材料，不能推断每个生产提供方均已安装 |
| [预测](../../codex-rs/hepta-agentd/src/intelligence_forecast_owner.rs)与[交接](../../codex-rs/hepta-agentd/src/intelligence_forecast_read.rs) | 分别处理预测与反馈、已经发起的读取及重送。无可核对答案时保留待定，见证保管和外部效果仍由宿主负责 |

## 实际检验

在独立构建副本使用 Rust 1.96.0、cargo-nextest 0.9.154、锁定依赖和已配对的 V8 归档及绑定。最初的调试构建中断，无终态的日志不计通过。关闭增量和测试调试信息，单作业编译。检查通过后定向运行 9 项，再跑 Agentd 整包，**394 通过、12 默认跳过**，定向项含在整包内。另显式运行六类默认跳过的资格入口，重复命令不累加到整包通过数。

- 单记忆的两种输入产生不同动作。确认原生调用 18 次。Sparse 和 MEM 的四种组合逐项改变其中一项，4 个生产、8 个独立消费进程，生产调用 20 次，消费调用 0 次。测试用 Sparse 观测与模型没有独立的任务得分。
- 同一已提交读集在反馈前后的 Q32 置信度从 2,172,339,200 变为 2,121,681,920，准备动作从 `action.read` 变为 `action.read.alternate`。用第二进程重新计算两次更新，终态一致。39 份文件共 217,063 字节，生产有 7 次记忆调用、3 次预测、2 次更新、480 次标量计算，冷复算另有 18 次标量计算。
- [UCI 381](https://archive.ics.uci.edu/dataset/381/beijing+pm2+5+data) 四批共 24 个月。独立五阶段执行按登记、首读、补读、结算、重送分成 50 个不同进程，逐笔核对四批与旧 HRA2 轨迹。每种执行均有 236 次决策、234 个可验证答案、2 个双空待定、4 次未发起。203 次首读命中、31 次补读命中。实际 269 次分区读取共 4,304 字节。每种执行有 968 次记忆调用、706 个预测或更新请求、74,794 次标量计算。交接原件 5,020 份，命令合计 259.862 秒，含命令启动。没有用不同进程数得出速度优势。

| 策略 | 首读命中 | 读取 | Brier |
|---|---:|---:|---:|
| 最新频率 | 212 | 260 | 0.076354 |
| 实际在线组合 | 203 | 269 | 0.102925 |
| 冻结组合 | 195 | 277 | 0.116260 |

表中对照费用由本次任务记录反事实计算。[新检验](JOINT_READ_PLAN.md)另行要求对照执行物理读取。对相同可验证项，首选不同则一边首读成功，另一边多付一次。无答案时双方均付两次。在线相对最新频率改选 21 次，改对 6 次、改错 15 次，净多付 9 次。相对冻结改对 10 次、改错 2 次、另一次未决，净少付 8 次。**未通过原先同时胜过两个对照的要求**。同表重复测量也不增加独立任务数。

`just fix -p codex-hepta-agentd --allow-staged --locked` 未改变目标文件。排除两个无关修改。首次格式化的临时 Git 副本缺基线，补基线后又把未跟踪的无关构建文件纳入范围。重新装配时补齐 just-shell.py，在只包含目标改动的副本从 codex-rs 执行 `just fmt` 成功。逐行核对，仅两处换行和一处换行及尾逗号。按仓库约定未在修复与排版后重跑 Rust。另从原件重跑四个 Python 审计，逐字节相同。

## 复现入口

测试使用离线依赖、`RUSTY_V8_ARCHIVE`、`RUSTY_V8_SRC_BINDING_PATH`、可用的测试 Codex 可执行文件和 Python 3.12.3。原始任务、日志、库与进程标识留在执行机。复现时从[来源目录](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/68d5180bbc9602e38489528eb76b3cc565b6a800/research/seven_cell_20261224)取得验证器和构建程序作为 D/hia，另放同一版的 `codex-rs/hepta-neuron/examples/mem_pair_native.py`。H 为 [Hepta 编译器](https://github.com/TrillionniumFoundation/Hepta/tree/62649f3b05e84ef1309837de52958ca6df8fb923)。四个 decay 模块用本地 GNU ld 2.46 重新链接，与来源构建的对象和共享库一致。记忆库复用[指定归档](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/3a6be922e44081db8c0c28a3970d43838e8f016e/research/cell_system_audit_20261223/persistent_frame_validation/cloud-payload.tar.gz)中 libcell_persistent_register_q24.so，未重编。归档 SHA256 为 `14a617ed6478be460b5006322b26ae69cc3b3452f2ee0a970bdf0c531b4db64d`。将该成员作为 D/hia/memory.so，核对联合回执中的资产摘要。下载 [CSV](https://archive.ics.uci.edu/static/public/381/data.csv) 作为 D/uci381.csv。D 使用全新绝对路径，TREE 为本次检出根目录。

~~~bash
set -eu
R="$D/hia"
A="$D/labA"
C="$TREE/codex-rs"
export CARGO_NET_OFFLINE=true CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0
export CARGO_PROFILE_TEST_DEBUG=0 CARGO_PROFILE_DEV_DEBUG=0
export NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
python3 -B "$R/build_more.py" decay "$H" "$D/nativeA" > "$D/buildA.json"
mkdir -p "$A/cold" "$D/readTrialP1"
cp "$D/nativeA/"*.so "$R/forecast_native.py" "$A/"
cp "$D/nativeA/"*.so "$R/forecast_native.py" "$A/cold/"
cp "$R/memory.so" "$R/mem_pair_native.py" "$A/"
cd "$C"
cargo check --locked --offline -p codex-hepta-agentd --tests > "$D/check_c" 2>&1
suite=(just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1)
qual=("${suite[@]}" --run-ignored ignored-only)
"${suite[@]}" host_path canonical_runner_uses_the_durable_running_generation_and_fence forecast > "$D/host_c" 2>&1
HEPTA_FORECAST_LAB="$A" "${qual[@]}" forecast_canonical_native_qualification > "$D/labA-forecast.log" 2>&1
HEPTA_FORECAST_LAB="$A" "${qual[@]}" forecast_cold_qualification > "$D/labA-cold.log" 2>&1
python3 -B "$R/forecast_cold.py" "$A" > "$D/labA-cold.json"
HEPTA_COMPOSITE_BRIDGE="$A/mem_pair_native.py" HEPTA_COMPOSITE_LIBRARY="$A/memory.so" HEPTA_COMPOSITE_ROOT="$D/tag_paired" \
  "${qual[@]}" real_hia_sparse_mem_pair_drives_two_causal_choices_in_cold_processes > "$D/evidence_paired.log" 2>&1
HEPTA_MEM_AGENTD_BRIDGE="$A/mem_pair_native.py" HEPTA_MEM_AGENTD_LIBRARY="$A/memory.so" HEPTA_MEM_AGENTD_QUALIFICATION_ROOT="$D/tag_mem" \
  "${qual[@]}" real_hia_mem_result_drives_canonical_agentd_selection_and_selected_evaluation > "$D/evidence_mem.log" 2>&1
"${suite[@]}" > "$D/scope_full" 2>&1
I="$D/uci-parts"
python3 -B "$R/read_data.py" "$D/uci381.csv" "$I"
for i in 0 1 2 3
do
    python3 -B "$R/read_run.py" "$C" "$A" "$I" "$D/readTrialP1/batch$i" "$i"
done
python3 -B "$R/read_audit.py" "$D/uci381.csv" "$I" "$D/readTrialP1"/batch[0-3] > "$D/raw_P1.json"
python3 -B "$R/read_score.py" "$D/raw_P1.json" > "$D/scored_P1.json"
python3 -B "$R/handoff_run.py" "$C" "$A" "$I" "$D/fivePhaseH1"
python3 -B "$R/handoff_audit.py" "$D/uci381.csv" "$I" "$D/fivePhaseH1" > "$D/handoff_H1.json"
python3 -B "$TREE/research/seven_cell_robust_credit/forecast_join_review.py" "$D"
~~~

比较工作量、动作、费用与有序行摘要。新运行的时间、日志摘要、进程、原件身份可变。验证器针对本次 406 项测试的构建，其他构建应单独登记。单靠摘要无法重建原件，正常退出后的冷开也没有覆盖进程在外部计费后且在写回应前中断的情形。
