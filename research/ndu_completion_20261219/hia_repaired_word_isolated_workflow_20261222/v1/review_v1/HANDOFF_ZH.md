# 修复树隔离 ordinary HIA 12＋4：源码交付
## 可执行路径
本组在已物化、已完成31项 Fake-process 回归的完整 Hepta 17a779bd 修复树上，使用原 hia_agent_worker stdin 接口。无需修改 x230 安装、创建新 opcode 或接续原失败 flow。原 service/runner/helper 字节保持 V3；新源码只是调用、来源绑定、原件保存和停止门。
新根：/home/qian-qi/.cache/ndu-hia-repaired-word-isolated-workflow-282018167c22-v1
真实执行依赖槽尚未取得；没有 probe、Core、Native、SMT 或新 HIA 的本组结果。

## 已有实际前置
- V3 materializer H1a2a68921d1-d253-188c0 actual0；完整父4452件、修复后4453件。materialization RESULT SHA764b7787e4c6b358bffef9af6fc87bab4feb9b07ce2260205c02360087509263。
- V3 31方法原 H1a2a68b14d1-d253-188f4 actual0，完整持久确认/双EOF，0fail/error/skip。RESULT SHA2009421b584653672ca4839fc9ad6d1ade72d600bd33aaf288e164e919601537。仅 Fake 子进程与真实临时 store，不当作 Native。
- PATCHED_TREE_MANIFEST 974810 B / 27aaddb0eb3e8f147cb9ebb56546e000cc7507a1d832f69a100625157e28be93；实际完整树在新流程前后再逐字核对。
- 新 SOURCE_BINDINGS 2361 B / 13e735c811fc548e766881aef3d73993c3f2fb470e49fe0900d2eadbe1666d37：7个 workflow 输入＋2个原 Owner/identity helper＋原20输入绑定，直接10项。

## 固定工作量与费用
- 原12正例组成一个 workload；4 ABI反例各一个 context；所有整数文本逐字继承。
- 35有 key 步骤＝9 artifact＋5 context＋5 candidate＋6 verify＋5 emit＋5 evaluate；另一次 manifest、一次有 key describe、有界正常 hia_read。
- 正例预期24 VM case observations＋24 Native measured calls、4原 child与8完整stream；5个实际 SMT obligations，6次实际 build、GNU ld 12条实际命令。
- 全部 link/query/reference/native/outer receipts 和完整 store costs 保留；各嵌套墙钟不重复相加。word fixture 无 Linear MAC 定义；不声称完整净收益、硬件/跨64字原子 CAS 或浮点 continuation。

## 两个明确请求
1. DEPENDENCY_REQUEST.template.json：90s/512MiB/CPU100，内部60s，只标准库读既有 z3-solver==4.15.4.0、libz3.so 与 ld 字节。仅默认site＋至多一个 Root 明确选择的已有 site；未取得身份，不能自动安装/换源或跳过。
2. WORKFLOW_REQUEST.template.json：660s/1GiB/CPU200，内部600s；先绑定真正 dependency RESULT 与 H0，再执行原35步，任一 unexpected/UNKNOWN/不完整即停止。
实际 runtime_selection/admission SHA 槽由 Root 填写；其余 argv/key/预算/目录固定。没有作者自行调用 process_start，也没有隐含自动续跑。

## 实现与审阅范围
source_v1/flowlib.py 核实际 envelope/profile/claim/ABI错误及四份输出binding；entry_common.py 绑定完整父树与 actual31前置；runtime_probe.py 只收当前依赖身份；worker_entry.py 使用原 ordinary worker；run_once.py 单次编排和首错保存；store_observation.py 只读本次已关闭journal。
有限静态修正包括同site重复 Z3 distribution 不被字典覆盖、metadata目录 canonical 检查，以及四个capture唯一序号；这些未作执行验证。
代码没有新 future import。没有独立代理对该完整 workflow 出具通过；review_v1/STATIC_REVIEW.json 明确为作者静审。

## 发布与保留
建议新 Git 前缀 research/ndu_completion_20261219/hia_repaired_word_isolated_workflow_20261222/v1/，保留相对路径，三组均少于500新增行。父V3来源按原公开位置引用，不复制完整树。
原 negative_u64 completed/incorrect、旧未保存stderr缺口和 UNKNOWN 全保留；本组只有成功后的真实结果才可证明这一个新隔离调用链，不能回填旧失败或宣称安装升级。
具体填槽、保留原件与调用顺序见 review_v1/DISPATCH_ZH.md；SOURCE_MANIFEST.json 给出完整字节清单。
