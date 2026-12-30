# 动态份额 Recorder 的有限控制扩展

## 发现与来源

原58b6 `modal_recording.py` 为6755字节，SHA256 `df6a1168034caa92f344be2316dc3d3545eb3cee86f815cb14cd572310bc495f`，其 `Recorder.__init__` 只接受 `1 <= max_calls <= 4096`。新 `ds_generate` 传5376、新 `ds_codec` 传12288，因此仅扩大 `ds_ledger.MAX_ROWS` 并不能启动新图，构造器会在科学函数执行前拒绝。该问题为源码确定的接口错误，没有通过运行候选发现。

完整原文保留在 `provenance/modal_recording.58b6.original.py`。其来源是已核 whole SHA 的原数据源ZIP，对应完整58b6文件锁；251份原Python正文的字节身份和 Recorder 类型约束文字搜索见 `RECORDING_PARENT_READSET.json`。没有发现调用者以 `type(recorder) is Recorder`、`isinstance` 或 `__class__` 作排除子类的硬条件；另全文审了实际 `modal_execution`、codec_hooks 和直接调用链。该搜索不宣称对任意未来代码证明类型兼容。

## 最小修改

新增 `source/ds_recording.py`，定义独立的新 `Recorder` 子类。仅允许两个显式整数上限5376、12288，拒绝 bool、其他整数和其他类型。先调用原构造器，以原允许的4096上限完成原字段和成本合同验证，再只改变这个新实例的 `max_calls`。没有更改原类、原模块、原505文件、其他 Recorder 实例或任何项目数值函数。

`call`、`snapshot`、`record` 全部继承原方法，没有覆盖。因而保留：

1. 成本先保留、请求先耐久、然后进入函数，返回值先耐久再计 returned_work。
2. 任意容量、成本、调用或ACK失败使失败状态生效；不退款，不在失败后继续调用。
3. 全行顺序、原id、每请求/返回/失败回执及实际进入字段不变。
4. 所有成本维度和单次成本仍由原 `cost` 验证。

`cost` 与 `codec_hooks` 直接导出原函数对象，尤其 codec hook 继续使用原函数的全局 `_HOOKS_ACTIVE`。这保证新动态 codec 与旧 ordinary codec 使用同一互斥门；没有复制一个与旧模块互不知情的锁。

两个调用者只改 import：`ds_generate` 和 `ds_codec` 的 Recorder 来自新模块，其他全文字节不动。`ds_mix`、`ds_budget`、`ds_transition` 的原 `cost` 不需更换。完整逐字差分见 `RECORDING_IMPORTS_EXACT.patch`。

## 数量与预算

每row最多13个flow动作、208个真实原子分支。每新增分支包含4个drive、1个mix、16个q.step、1个rollout和2个compose调用，共24次。沿用原2304行保守额度，再给新增128个分支3072行，得到5376。

两row最多422个codec bundle，target前13行/bundle，完整reward后22行/bundle，分别5486、9284行；新上限12288包含这两者。`ds_codec.ledger` 仍逐原维度严格核完整次数；12288不是实际完成次数。`ds_ledger` 的64行页面仍有完整原sidecar和顺序，不截断剩余行。

这些是有限逻辑调用预算，不是CPU、RAM、磁盘或全生产期限的证明；后者由 root 的新外层单独冻结。原始图的科学结果、生成质量、风险/策略值以及任何实际均未执行或预填。

## 静态闭合与未来拒绝例

本次只进行来源/字节/AST和父子方法关系的静态核验，没有实例化任何 Recorder，也没有调用其方法。源级核验应确认只有 `__init__` 被覆盖、三方法仍继承、两function alias原样、两个调用者差分各只有一行。

未来真正软件资格可验证：非注册cap及bool拒绝；超过已注册cap的下一条请求拒绝；超成本的请求在函数进入前拒绝；ACK失败不计durable return且禁止后续调用；失败成本不退款；普通hook与动态hook交叉嵌套拒绝；所有成功行完整回读。它们当前仅是计划，不能记为已经执行的测试，也不能用合成测试替代完整生成图实际。

作者为 ndu_theory_resume。本新增控制模块需 root 或其他代理独立审阅；同一作者在动态数学核心的peer范围不等于对本控制补丁作独立批准。
