# K256 单公开交互参数：一次实际 Python 验收计划

固定候选为Root发布的 PUBLIC_SCALED_CROSS_ACTOR_CANDIDATE.json（8c79a878112b15cd1bfb3fcc7dc1f9b32c3ce3a5，60644B，SHA256 23e1194f2026ec858e889fabb8fb129160732de33cf1f80bf321221f62a75ead）。原K1构造及原additive验收记录保留原字。本包不选尺度，不fit，不调用oracle、teacher、encoder、flow或新rollout。

## 本次实际执行

唯一科学入口把完整800×4和4bias整数码转成精确p/2^24 F64，逐整数核原C，调用原quantized_critic及quantization_certificate，实际生成8个typed head和24个MASTER/HEAD/EXPORT原件，再将实际HEAD.value读回model。对完整旧88公开key，调用原critic_projections与新single_cross_critic_scores，以原legal mask和tie→3核slot。

新组合器固定K256、offset8192、signed numerator−7、denominator131072：J=−RNE(7(l+8192)(r+8192)/131072)，m1+=J、m2−=J。原side/control RNE保留，J另加一次原signed RNE。5个numeric/export源与risk_runtime.py完整原字。这是新reader类，基础权重仍受原C约束，不能归入旧additive类。

核心只消费候选weights/bias，绝不把候选的V8分数或鲁棒性记录当Python结果。每行实际生成projections、J、mixed/score、ties和selected；trace由同次调用填写，不重算J或多跑head作装饰。失败保留相应行和部分状态，不重拟合、不自动重试。

## 旧policy与完整88连接

科学H只读原COMMON_CLOCK_GRAPH.json（6376979B）与原unrestricted ADAPTER_RESULT.json（1717726B），并核原RESULT/MF及3份完整H/Root旁证。原H为rog/1a2b604f1c0-d253-3a502，完整终态H0；其2438flow已发生，本次不重放。

旧policy须为EP11、uniform FIT64、两risk预算(10,11)、complete/optimal_value_enclosed。新版删除forbid_233_2、BRANCH_02和238-key裁剪假设，遍历原完整结构菜单，检查240-key registry及共享slot表，再核整个saved selected闭包、64world恰一次终端和485-node旧witness。

Root的ROOT_OLD_POLICY_VALIDATION_INPUTS.json（7d951fd7eaa5af00ec70512ba63a5a631bf6a16b，557211B，SHA cfd297664588493bed97ef5dcc466e90f20fa0945466649de2f6c47187f307bb）为冻结源成员。88行完整800整数、mask、目标与审计gid/key_id均与原graph/policy逐项相等；gid/key_id不进模型。旧1635真实mask=[true,true,false,true]也在其中。

源连接feature cap=(原允许320 choice occurrences+240 registry+88 fixture)×800=518400，保留原320 occurrence上界，不把240个不同公开key偷换为通用节点上界。

## 数值、算术和费用

全原head域|head|≤8Q下，|7乘积|≤126116183198924800<2^57，|J|≤962190118400；保守|mixed|≤962469039616<2^40。Root内缩C界再紧160，二者相容。原53Q/8检查保留在融合前，融合后用宽整数界。仅用Python int或经证明的signed64，不以F64/32位替代全域运算。

88个key实际计划执行704个原head、1081344个projection乘法、11264个control乘法、352个control返回/score字。新增176次已有projection读取、176次shift add、88次变量乘法、88次常数乘法、88次signed RNE、176次score调整。guard、类型检查及序列化开销不冒充已被这些类别穷尽。

完整slot匹配证明参数实现旧policy；在输入、mask和transition核保持时，同操作路径/固定P/task assessment可由第一次分歧归纳继承。旧NDU、名义费用及clock仍要求运行时把新增有界算术纳入同一已注册服务，故输出明确保留same_fee_clock_requires_extended_service_admission=true。本H不自动作免费费用认定。

## 创建、运行与失败边界

18个native源成员中11个Python。仅ROOT_OLD_POLICY_VALIDATION_INPUTS.json可达1MiB，其余源仍512KiB；SOURCE_FREEZE在导入前和结束后逐文件完整核验。Root四个AUTH字段及两个request digest槽保持未填，Root以真实正常发布及材料化receipt填写。

材料化只create新root/source_v1/transport_v1：18源、AUTH、3个旧H旁证共22 payload。11文件compile-only，22文件完整读回两次，receipt再完整读回两次；最终23文件，run_v1仍不存在。原1MiB stdin cap保留，完整未填AUTH配置829632B；读8MiB、写2MiB、256MiB memory和work90/final110/H120s边界保留。不改旧原件。

科学请求维持512MiB memory、CPU100%、nice10、work90/final110/H120s、read512MiB/write32MiB、32正常输出/31MF成员和68 fsync上限。输入、参数、源码、AUTH、旧旁证与stdlib/maps在结束时复核。可捕获失败保全已写前缀与partial state；硬杀只保证已经写出的原件，不保证内存中的当前行。

本包actual H/材料化/运行槽全未填。该agent未执行Python；静态JSON/数据/源码连接完成82项检查，六文件52hunk父delta已前后双向exact。源码已提供完整请求和失败处理，但实际成功只能来自Root后续原H、完整stdout、32原件及独立接受。

新旧数值类和费用前件保持分开。旧native容量差、旧负结果、K1原证据均不改写；Root的K256构造/±256tick分析只是本次固定输入来源，不替代真正8次typed export及实际old88读出。
