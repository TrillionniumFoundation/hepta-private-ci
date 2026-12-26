# 选中哪个终端动作，下一项任务是否真的执行了它

[多项配对评价](EVALUATION_PANEL.md)核对的是 B。普通任务下一步还需要确认 C 的实际决定、结果、选中模型和持久检查点一致。原有受信宿主能通过通用学习端口提交下一项使用回执。对专用表格终端，这次增加一条从面板直接接到使用核验的路径。

## 约束和证明范围

1. [面板](../../codex-rs/hepta-agentd/src/learning_panel.rs)保留打开时的学习日志头。进入 NextUse 后，[打开下一项](../../codex-rs/hepta-agentd/src/learning_panel_use.rs)重新核对完整 B，逐项要求原评价前驱、相同评价结论和证据摘要、持久选择的 32 字节及其摘要一致。新运行号必须未在前段决定或结果中出现。账本不能在最后一对与使用窗口之间夹入其他记录。
2. 从已按参数、模型包和动作列表验证的两种动作中，根据实际采用或保持取得唯一预期动作。在 C 启动前登记运行号。新账本后缀须恰有一条认证决定和一条认证结果。要求决定动作相符、运行号和目标一致、结果完整、观察主体与生成主体分开。结果可以是零分。正确执行和回答正确分别记录。
3. 检查点必须恰为选中包的摘要与 C 结果事件摘要的拼接。更新还需要旧包和新包的切换记录。保持原代则不接受切换记录。核对观察者交来的回执、证据、操作和分区，再经[普通学习日志](../../codex-rs/hepta-agentd/src/learning_runtime.rs)的同一代际检查与持久见证确认。不会为缺少的回执自动生成一个结果。

在该路径上，若实际决定动作和所选动作不同，窗口内的决定记录就无法通过比较。把其他任务的结果放到正确检查点中也不能通过同一运行号、事件、历史签收和连续前驱的联合核对。这项结论依赖原来授权的账本、捕获方和学习宿主。两个头如果给出相同动作，仅凭动作无法识别是谁完成计算。仅核对动作和绑定记录仍不能证明任意远程服务确实加载了指定权重。

## 真实回归和负例

- [面板用例](../../codex-rs/hepta-agentd/tests/support/learning_panel.rs)有六项定向测试。新增反例先得到通过评价的候选，下一任务有真实签收，却执行了另一个动作。新接口拒绝确认，文件长度未增长，再次请求时仍停在 NextUse。另检查了旧运行号、改动过的 B、截断选择、错误证据、截断检查点、错用 B 签收、切换记录矛盾和重复提交。
- [外部日历用例](../../codex-rs/hepta-agentd/tests/support/learning_cache.rs)复用[原有 UCI 任务](CACHE.md)。八项使用均调用新的核验入口，四次采用、四次保持、八次重新起进程恢复。与原有 136 次终端调用的完整任务交互逐字节一致。首个 C 仍为 3/8。该数据已使用过，此处只衡量接入和回归。宿主真实运行了 Agentd 和签收流程，响应服务仍为受控回显，证据配置是测试用的。
- [独立检查](panel_use_check.py)比较完整交互并复核默认测试名称。[结果](panel_use_check.json)显示保留原 406 项和新增 1 项，407 项全部通过、13 项默认跳过。需独立任务服务的日历测试另跑一次通过。未把默认跳过项目计作通过。

首次编译的测试断言直接比较不支持相等判定的错误类型，改为传播失败后定向 6 项通过。第一轮完整测试沿用了过长的临时路径，381 通过、25 失败、1 超时。24 项的输出中有控制套接字绑定失败，其余两项分别为响应核验失败和超时。单独换到短的私有临时目录重跑同一套件，407 项都通过，执行用时 158.088 秒。不能从这一轮恢复单独确定另两项的根因。

随后按项目顺序运行 just fix 和限定修改范围的 just fmt。静态检查仍有警告，包括测试中已有的 expect。未纳入自动整理触及的两个无关文件。九个 Rust 文件在测试与最终格式检查之后逐项字节相同。未在排版后重复测试。

## 未覆盖的边界

新入口是显式选择的窄接口。旧的受信端口仍存在。没有更改控制套接字、默认命令行的模型提供方、授权、独立评估方或发布路径。面板到使用的中间窗口是进程内对象，最终确认后的恢复已测。确认前进程丢失后的重建、在同一大账本上并行插入其他任务、通用神经权重及真实外部执行成本还需要专门验证。

## 重放

按[原配置](CACHE.md)准备独立的 TREE、V8、测试可执行文件和一个短的私有空目录 D。保留原始 UCI 文件为 uci275.zip，不把私有日志提交到 GitHub。以下命令从发布的最终代码开始，首次新用例在默认套件中覆盖。

~~~bash
set -euo pipefail
umask 077
export TMPDIR="$D"
R="$TREE/research/seven_cell_robust_credit"
Z="$D/uci275.zip"
cd "$TREE/codex-rs"
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TERM_COLOR=never NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
suite=(just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1)
socket="$D/cache.sock"
python3 -B -S "$R/cache_owner.py" "$Z" "$socket" > "$D/result" 2>"$D/status" &
owner=$!
for i in {1..100}
do
    grep -qx ready "$D/status" && break
    sleep 0.05
done
test -S "$socket"
HEPTA_TEST_CACHE_SOCKET="$socket" "${suite[@]}" --test learning_runtime --run-ignored ignored-only calendar_refresh_with_external_questions >"$D/focus" 2>&1
wait "$owner"
cmp "$D/result" "$R/cache_owner.json"
"${suite[@]}" >"$D/full" 2>&1
python3 -B -S "$R/panel_use_check.py" "$Z" "$D/result" "$D/focus" "$D/full" | cmp - "$R/panel_use_check.json"
~~~
