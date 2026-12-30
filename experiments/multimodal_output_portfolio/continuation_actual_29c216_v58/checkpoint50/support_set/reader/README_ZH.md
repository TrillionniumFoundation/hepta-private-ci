# 概率对偶 active-set v2 独立 saved reader

本包核完整保存结果，以 pairwise C、精确 Fraction、端点平方和完整 KKT 证书独立验证闭式支持集结果。当前仅源码交付：没有运行 reader、producer、求根、模型、H、云或 Git；没有任何 actual PASS。

## 审阅入口

先读 `SCHEMA_PROPOSAL_ZH.md` 和原字共同合同 `RESULT_SCHEMA.json`，再读六个数学模块：

| 模块 | 职责 |
|---|---|
| source/asr_exact.py | 严格 JSON/类型/有理数、受界运算、Q96 平方见证 |
| source/asr_inputs.py | 全20输入和原 candidate_q 语义、完整值并列组 |
| source/asr_support.py | 已保存全前缀、pairwise C、全部支持/非支持条件 |
| source/asr_case.py | qhat、值/q/τ/梯度区间、β0和τ下端0分支 |
| source/asr_core.py | 唯一固定输入与producer来源、20行及完整计数 |
| source/asr_suite.py | 16份完整负例、注册拒绝原因及52份数学原件 |

两项外层为 `source/asr_host_io.py` 和 `RUN_SAVED.py`。它们提供create-only有界child、完整source/input前后核、四项root审阅门与失败前缀。不包含H调度、installer、归档或云所有权流程；future normal只能由root补真实来源并经相应载体准入后使用。

## 调用接口

`asr_core.verify_bytes(input_raw, result_raw, expected_source_invariants)` 读取完整固定输入和保存RESULT，不写文件。返回完整20行的保存关系结论，明确不自行宣称actual来源/运行资格。

`asr_suite.check_complete(input_raw, result_raw, expected_source_invariants, write_original)` 先保存正例和每份负例完整原文。回调须create-only、fsync、全字回读，精确返回 `{path,bytes,sha256}`。本包的Writer实现该回调；root若换载体必须保留完全相同的原件和失败语义，不能用只留摘要的回调。

`RUN_SAVED.py` 的命令参数固定为reader MF SHA、root review原件/SHA、producer MF、完整RESULT、producer root actual admission、全新输出目录。所有数学读回在独立新进程，原producer和旧checker不导入；旧源码在provenance仅为可审原件。

## 固定注册和判定

完整输入为13,600 B / `3ac15b232c7c3af9b416be0b2b722bcfe9193557bf69738cd5c243f5af9af982`；前14对象和原b972完全相同，后6例由root指定。最终理论为18,001 B / `47d227d452ab182b8c5339d2bf283eb1f44acbb7bacdb1ef481bf4c5740e1273`。旧理论/输入草稿和Stop修正均完整保存。

20例、61原子、40全前缀、127坐标条件、39保存根见证。reader对已保存全部前缀逐项核验，不生成额外候选、不重新求根。q是价值导数/风险权重，law梯度独立为指定gauge；生成名义p不被替换。qhat是独立精确可行见证，通常不是精确最优点。β0仅右侧β导数；τ下端0时除τ的导数为null，值/q继续有效。

LOCAL_WIDTH_MET只描述值区间宽度≤1e-6。BUDGET_HOLD的原字段保留，但不把格式错误、KKT错误、来源不符或未完成执行改称宽度HOLD。固定完整规范输出的值区间至多一个Q96 tick；这不是运行时、内存或梯度宽度保证。

## 完整负例

每个负例都保留完整INPUT、完整变异RESULT、准确JSON pointer、实际拒绝code/path/message。十六项为缺行、拆并列组、非前缀支持、改P/C/M、零边界误入活动集、破坏qhat概率、非Q96/假精确/反向端点、q冒充law梯度、β0奇异式、改h导数、false冒充零调用计数、来源pin变更。不会用任意异常代替注册的具体语义拒绝，也不会预填这些尚未发生的结果。

## 资源及待实际准入

child工作120+收尾60/绝对180秒、CPU90/120、AS256MiB、单CPU/nice15、单件3MiB、64MiB非退款总raw帽、64文件。完整源≤1MiB/64payload。一次正常52数学原件加entry元数据62件，失败可增一份前缀。完整证明和各角色上界见 `RESOURCE_AND_FAILURE_ZH.md`。

`ROOT_REVIEW.template.json` 四flags/passed全部false，actual为null。producer实际admission/RESULT和reader自己的最终MF需由root绑定。`EXPECTED_SOURCE_INVARIANTS.json`只固定来源字节，不代替真实运行准入。整体ZIP、H原文、job身份和stdout/stderr分页仍属后续外层工作，当前没有执行。
