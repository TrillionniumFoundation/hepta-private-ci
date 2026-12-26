# 给成批选择加上可核验的边界

[预先冻结的四条路径](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/4590bd2cd572b5548977a7eb181f2ff3b31f6cb6)全部按计划完成。单项胜出不能再决定这套可选规则。第一项四次都是候选胜出，完成其余比较后，只有一次允许更新。默认单对接口与已发布的定价接口保持各自定义。

## 行为与证据

[学习入口](../../codex-rs/hepta-agentd/src/learning_panel.rs)把顺序、任务摘要和两次运行标识纳入评价规则。[固定模型读取](../../codex-rs/hepta-agentd/src/learning_heads.rs)与单对接口共用，从原训练结果及持久化字节取得动作。在同一传感器上重复比较，范围为 3 至 16 项。窗口始于冻结后、执行前的终端账本头。只读核查要求接下来的 4n 条记录按顺序形成完整的决定和结果链，结果为二值，使用同一评价方身份、控制方、签名凭据、权限范围和代次，各自与生成方分离。来源运行与既有认证事件的标识不能再用。并发追加或过期时拒绝给出结论。

[宿主试验](../../codex-rs/hepta-agentd/tests/support/learning_panel.rs)每次有两笔实际 A，训练得到 read，固定父代为 abstain。按预定计划在守护进程上跑了四条路径。C 统一以 read 为正确答案。每条启动一次，合计 8 笔 A、26 笔 B、4 笔 C，76 条决定与结果记录。

| B 胜 / 负 | 总差 | 最坏一次更改后 | 选择 | C 动作 | C 得分 |
|---|---:|---:|---|---|---:|
| 3 / 0 | 3 | 1 | 采用 | read | 1 |
| 2 / 1 | 1 | −1 | 保持 | abstain | 0 |
| 1 / 2 | −1 | −3 | 保持 | abstain | 0 |
| 2 / 2 | 0 | −2 | 保持 | abstain | 0 |

验证了错配模型、重排、缺项、重复、额外回执和修改后的计分被拒绝。四次均在 C 前两次读取完整窗口，第二次未增加任务。C 追加后，旧窗口不能充当当前证据。关闭服务并重新打开日志与见证，恢复出的整个状态和选中模型一致。这一步在同一测试进程内完成。原有[两代单对试验](SUCCESSIONS.md)另测了新进程恢复。

正确答案由测试宿主设定，动作经测试生成服务回显。两个不同任务摘要也不能证明实际题目一定不同。运行标识、账本、模型与凭据的一致性只覆盖已声明的接口部分，真正的任务来源、同题分配、独立标签和信任根仍须外部保障。没有估计正确率的总体置信下界。三个保持的场景都错过 C 的正确动作，说明不能把抗标签变化当成改善将来表现。

## 证明与交叉核验

固定两边全部动作，允许任意至多 r 项重设标签。记候选单独命中 w 项，父代单独命中 l 项，总差 s=w−l。每项使差值下降至多 2，故 s>2r 保证任何允许的更改后严格领先。反向若 s≤0，无须更改。若 0<s≤2r，取向上取整的 s/2 项候选独胜题，数量不超过 w 或 r。改成父代动作是合法标签，每题恰好损失 2，严格领先消失。相同输出的题不影响该论证。此处允许替换为任意合法动作，若标签域受额外限制，该必要性结论需要重审。宿主此次固定 r=1。

[HIA 内核](panel_cells.hepta)先查计数域，非法输入返回无符号最大值，只有全部字段不大于 16 才做加法。比较 w 和 l+2r 时右端最多 48。[独立枚举](panel_margin.py)用两种办法核对符号。其一允许选中的票降到最差值，遍历 n 为 3 至 16 的完整计数格及异常输入。其二对 n 为 3 至 5 的所有二进制动作、初始标签和所有替换标签按汉明距离重算，不调用不等式作参考。两种办法可达的最小分差并不总相同，核对的是能否保持严格领先。

两台 x86 主机分别从源码构建原生对象。[内核清单](panel_kernel.json)和[完整计数摘要](panel_margin.json)逐字节一致。每台 546,585 次调用，含合法计数 12,572 项、非法计数 314,873 项、小规模二元答案 219,136 个半径判决以及 4 条指定路径。37,376 个动作与原标签三元组共比较 1,118,208 个替换标签。四条路径按测试名和事前规则与 Rust 核对。HIA 不在本次守护进程的签收路径内。

## 重放

按[编译说明](FORECAST_JOIN.md)准备同版依赖、V8、监督程序及 HIA 编译器。D 为新的绝对临时目录，H 为编译器目录，TREE 为本提交根目录。结果比较不依赖耗时或进程号。

~~~bash
R="$TREE/research/seven_cell_robust_credit"
cd "$R"
bash evaluation_panel_build.sh "$H" "$D/native"
python3 -B -S panel_margin.py "$D/native" | cmp - panel_margin.json
cd "$TREE/codex-rs"
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
export CARGO_TERM_COLOR=never NEXTEST_TEST_THREADS=1 NEXTEST_RETRIES=0
suite=(just test --locked -p codex-hepta-agentd --retries 0 --test-threads 1)
"${suite[@]}" --test learning_runtime learning_fit::panel:: >"$D/focus" 2>&1
"${suite[@]}" >"$D/all" 2>&1
python3 -B -S "$R/panel_host.py" hepta-agentd "$R/panel_margin.json" "$D/focus" "$D/all" | cmp - "$R/panel_host.json"
~~~

[宿主摘要](panel_host.json)由[解析器](panel_host.py)校验测试名称、状态和文件身份。单线程无重试，定向 5 项全部通过，整包 406 项通过、12 项默认跳过，测试阶段 161.196 秒。随后针对 Agentd 执行 just fix 和独立索引的 just fmt。排除两份无关自动修改。八个提交文件均与测试时完全一致。静态检查仍有警告，排版后未重复测试。

[下一步](CACHE_PLAN.md)在公共分时数据上比较刷新与持有，分开计分和实际代价。
