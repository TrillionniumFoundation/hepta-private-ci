# 根审阅后的一次有限验证合同

## 1. 明确不具备的实际输入

本次仅源交付。没有在本包填写 DS producer 的新成功 job、原独立 reader 的实际 PASS、root flags 或未来 witness 结果。如果它们尚未存在，`EXTRACT_DS` 必须保持未运行。不能用 DS source peer、安装、半个归档、旧 J/f4/其他 reader PASS 替代。

本包不另开 DS producer，也不调用任何远端服务。后续根唯一负责实际调度、取得原件、审 source 及填写 root admission。

## 2. 固定顺序

1. 固定本包 MF 和 `COPY_MAP.json` 全部原字副本；根审新 14 Python 及数据合同。原 DS、原 gate 都不变。
2. 固定 DS 成功 producer/reader 的完整原 archive/report/receipt、reader 四原 normal；将它们的真实绝对路径与全 SHA 填入 extract input。原 source ZIP、producer 四 normal、binding 与 critical files 由 reader/producer archive 取出。
3. 根检查实际来源后填写 `ROOT_ACTUAL_ADMISSION` 五 flags、两 job id、本包 source MF 和 input identity。不得由准备脚本自动设 true。
4. 一次 `EXTRACT_DS`。保存完整结果、原始 stdout/stderr、所有阶段文件，失败保留，不自动再开 key。
5. 按固定三例顺序分别运行 actor、witness、route、原 gate；每例使用独立 `case` 和独立输出目录。共享只读提取原件，不重复 producer。三例的 negative/无改善/HOLD 都保留，不只发布有利者。
6. 根完整核各 source-close、正常退出和完整输出后，可给“此 DS 保存图上的条件策略值/误差关系”实际准入；仍不能给共享 W 训练、真实在线部署或泛化准入。

阶段 normal 中 `CASE` 只是明确模板占位。正式 normal 须换成对应已登记 case；extract 使用唯一 `extract-first`。所有 path、source SHA、input SHA、key 在派发前形成一份完整原字 normal，不能在重试中悄悄变更。

## 3. CLI

使用根已审的完整标准库 Python；示意中的 `SOURCE`、`SRC_SHA`、`INPUT_SHA`、`OUT` 均须替换为完整真实值，不能原样派发。

```text
PYTHON -I -B -u SOURCE/source/EXTRACT_DS.py --input EXTRACT_INPUT --input-sha INPUT_SHA --source-sha SRC_SHA --output EXTRACT_OUT
PYTHON -I -B -u SOURCE/source/MAKE_ACTOR.py --input ACTOR_INPUT --input-sha INPUT_SHA --source-sha SRC_SHA --output ACTOR_OUT
PYTHON -I -B -u SOURCE/source/MAKE_WITNESS.py --input WITNESS_INPUT --input-sha INPUT_SHA --source-sha SRC_SHA --output WITNESS_OUT
PYTHON -I -B -u SOURCE/source/VERIFY_ROUTE.py --input ROUTE_INPUT --input-sha INPUT_SHA --source-sha SRC_SHA --output ROUTE_OUT
PYTHON -I -B -u SOURCE/gate/VERIFY_ACTOR_INTERVALS.py --input WITNESS_OUT/GATE_INPUT.json --evidence-root WITNESS_OUT --output NEW_GATE_RESULT
```

五个入口的 `--output` 都是父目录已存在而本身尚不存在的新目录；原 gate 在其中写 `RESULT.json` 或 `FAILED_PREFIX.json`。原 gate 源码自身保留其原 CLI 和关闭边界，不由本包改造。该旧 gate 没有本包前四阶段的 source-before/after 外层；根需在它的实际 normal/字节验收中明确核原 gate/source/input 身份，不能把新 route 的 source-close 冒称同一次 gate 的 source-close。

## 4. 三个固定 case 的原理

| case | baseline | proposal | 要验证什么 |
|---|---|---|---|
| identical_stop | 全部 Stop | 同一全部 Stop | 保存路线、别名、同动作优势精确为零；不能因区间宽度虚构严格改善 |
| stop_to_uniform | 全部 Stop | 合法时 U flow，否则 Stop | 完整两次 flow 的 own children、费用及固定 μ；没有改善承诺 |
| uniform_to_visible_reset | 合法时 U flow | root U；在允许处优先一次 reset；之后按已发生原子 0/15 选 TA/IV | 真实 reset clock/cash/entry carry；policy 不读 future/target/teacher；所有不利值保留 |

每个 actor 的共享五个 head 使用同一个九维参数矩阵，跨两请求和所有节点不变。这不是按节点储存 teacher 动作。`infer_current` 不进行 file I/O，输入没有 hard/概率/children/target 字段；训练路线仍需另作。

## 5. 未来负控制（本轮未生成、未运行）

在根批准的独立负例目录复制某例实际 gate/route 输入，保留原正例。只运行相应 saved checker，不重算模型或 witness：

- 将一条 gate hard 改为 `2/1`：应由 gate 的 [0,1] 门拒绝。
- 将一个已有 sqrt bracket 改为 `[0,0]`：应由 gate 的 `sigma≥1`/平方门拒绝。若实际没有 flow，可选 initial bracket。
- 改 gate 的一个节点 identity 而保持其余不变：route 必须拒绝。直接改已 pin 文件会先触发完整文件身份门，不能据此声称已经走到内容关系检查。
- 改一个保存 actor 分数或选取另一已登记 case 的参数：route 必须拒绝。同样记录真实首个拒绝条件；若要专门检验后面的分数/first-tie 关系，需要另审一个自洽重新 pin 的负例 fixture，不能默改成功源或把单个 SHA 拒绝当成语义门覆盖。

这些负例都需要原正例已成功、固定单次 normal 和各自输出。本文只登记应拒绝的关系，不填任何实际拒绝结果，也不把“设计了负例”算作测试通过。

## 6. 可得结论与下一实现

成功 route+gate 只证明：在固定真实 DS 图、固定 W、固定 target/reward law、固定 μ 和原合法动作费用下，所给 source actor 的保存预测被正确评价，baseline/proposal 各自使用 own children，full-class upper 和有限 regret 来源正确。

它不使离线 teacher 自动成为部署策略。可训练后继应另行规定训练/验证分割、critic 参数、actor 参数与真实 current-state 适配器；训练可使用终端 reward，但推理 ABI 仍不得加入该 reward、target 或未来值。联合 encoder/概率/共享 W 反向由另一独立源码线处理；本包没有改其梯度定义，也没有执行任何参数更新。

如果批次仍只有 source-only 而没有原 DS 成功 actual，这份合同就是准确的下一步：等实际来源闭合后一次提取；不为填表另造 synthetic DS 成功或重启昂贵 producer。

