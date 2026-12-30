# Hepta HCSN 直接赋权与分化实验

本目录保存可运行的研究模型、原始结果摘要、对照和失败记录。使用 CPU 直接写入权重。感知和语言任务分别标明额外数据。**尚未得到通用基础模型，未开放设备动作或生产自修改。** 研究分支没有改变主干默认运行路径。

## 直接运行

在完整仓库检出中的本目录执行。已验证 Linux x86-64、Python 3.12、NumPy 2.3.5、SciPy 1.17.0、C11 编译器 cc。HIA 需要仓库里保留的 q24_lerp 源文件、core 与已固定的本机二进制。以下命令无网络、无数据集下载、无 GPU、无用户应用操作。演示数据为人工指定。

~~~sh
export OPENBLAS_NUM_THREADS=1
python -B run_stem.py --demo
python -B run_stem.py --demo --variant balanced
python -B intent/route.py 'Play a song from the 1990s'
python -B intent_field/field.py 'Find a movie theater for a show tonight' both
python -B intent_field/field.py 'Find a movie theater for a show tonight' base
~~~

[三路数字入口](standalone/README_ZH.md)接收轨迹、8×8 栅格和 8 kHz PCM16 的任意非空组合。权重能输出候选或拒绝，离线 HCU1 帧无执行权。英文入口区分七类，无法处理任意语言与请求。通过 base 与 both 选择父权重或局部修订，不能据此执行设备动作。

## 证据导航

|要核查的问题|实现和复验|主要限制|
|---|---|---|
|为何选择双状态事件核|[架构比较](ARCHITECTURES_ZH.md) · [历史对照](history_audit/HISTORY_ZH.md) · [4,665 份文档](coverage/README_ZH.md) · [权重编辑论文](WEIGHT_RESEARCH_ZH.md)|有界时序状态和完整首达分布具有不同含义，未证明全任务最优|
|时钟与权重怎样落地|[状态方程](STEM_CHECK_ZH.md) · [HIA θ](HIA_THETA_ZH.md) · [原生定点读出](native_head/README_ZH.md) · [整数运算](ready_circuit/README_ZH.md) · [时钟实验](clock_organ/README.md)|部分数值仍由宿主实现，精确规则不代表自然任务可靠性|
|三种规模是否带来收益|[0.1B、0.5B、1B 构造与重建](TRACE804_ZH.md) · [三档完整读回](TIER_RESULTS.json) · [偏置对照](tier_pen/FOLLOWUP_ZH.md)|大文件按档释放。使用原固定 Git 对象及 --keep 可重建。未证明大规模优势|
|父权重能否跨传感器分化|[笔画](PEN_PROTOCOL_ZH.md) · [图像](optical/README_ZH.md) · [均衡](optical_balance/README_ZH.md) · [逐代](optical_lineage/README_ZH.md) · [合成声学](voice_output/README_ZH.md) · [编辑](speech_edit/README_ZH.md)|类别相同，图像依赖派生地址，声学效果未由独立听者验证|
|能否理解新请求|[七类意图](intent/README_ZH.md) · [手写 Transformer](intent_control/README_ZH.md) · [局部编辑](intent_field/README_ZH.md) · [多轮槽位](task_memory/README_ZH.md)|初版两列在 13,765 条中判对 13,004，深度补偿后 13,036。三类各退步 1 条|
|能否保持并撤回|[七职责与参数场](FIELD_ZH.md) · [隔离候选](direct_owner/README_ZH.md) · [反馈交接](feedback_handoff/README_ZH.md)|需可信宿主、同序输入和独立复查，不能撤销已发生的外部效果|
|能否持续自我改进|[跨仓](OCTOBER_TRANSFER_ZH.md) · [延迟反馈](delayed/README_ZH.md) · [收益分摊](credit_assignment/README.md) · [跨域风险](disagreement/README.md)|跨来源、逐代、强固定对照均有失败，不能自动晋级|
|能否操作真实应用|[Android](ANDROID_ZH.md) · [隔离表单](live_form/README_ZH.md) · [输出回读](OUTPUT_TASK_CHECK.json)|推理与数字编码已跑。隔离表单 8/10，手机系统应用及第三方宿主未验证|
|三档权重真正读了多少|[完整前向](tier_intent/README_ZH.md) · [来源核对和修正](tier_intent/CORRECTION_ZH.md) · [判决余量](tier_check/README_ZH.md) · [内部写入](tier_circuit/README_ZH.md)|三档都跑了已见的 700 条，完整读出未超过小模型|
|深层写入能否迁移|[逐层补偿](depth_transport/README_ZH.md) · [跨任务](depth_transfer/README_ZH.md) · [按语义重建](semantic_transport/README_ZH.md)|大批结果用低维等价路径。更换任务后读出可辨，未得到稳定新增收益|
|编辑会损伤什么|[新来源 CLINC](cross_intent/README_ZH.md) · [局部扰动](field_risk/README.md) · [事件风险](jump_ndu/README.md) · [逐代资格](lineage_risk/README.md)|旧面板全部保持也能新增范围外误收，未得到真实外部回执|
|意图能否形成可消费的结构|[53 个槽位](slot_expansion/README_ZH.md) · [自然请求](slot_replay/README_ZH.md) · [多值记忆](slot_memory/README_ZH.md) · [事务回放](slot_replay/TRANSACTION_ZH.md)|严格事务条件下完整正确 8,376 / 13,765，草稿仍有 4,540 条错误|
|跨语言如何分化|[双语词场](bilingual/README_ZH.md) · [新生与撤回](pair_edit/README_ZH.md) · [原生合并](hia_lineage/README_ZH.md) · [复核](pair_edit/NATIVE_ZH.md) · [256 个子集](pair_edit/SEARCH_ZH.md)|代理指标通过的 8 组与目标同时改善且误收未增加的 18 组没有交集|
|能否比较候选真实损益|[封闭清单协议](finite_feedback/PROTOCOL_ZH.md) · [成对界与 NDU](finite_feedback/BOUND_ZH.md) · [新动作层](action_field/README_ZH.md) · [成对审查、全表和撤回](finite_feedback/README_ZH.md)|清单内损益不同于未来服务风险，不得用于发放执行权|
|如何提取日期和时刻|[日期与时刻](bilingual_slots/README_ZH.md) · [首轮测量](calendar_eval/README_ZH.md) · [边界权重](clock_spans/README_ZH.md) · [六分区](transport_eval/README_ZH.md) · [循环权重](loop_field/README_ZH.md)|仅计日期与时间位置。新提取在六组无标注句中都增加了误报|
|真实运行了哪些设备步骤|[临时窗口](calendar_form/README_ZH.md) · [双桌面](calendar_eval/LAB_ZH.md) · [手机 ART](android_calendar/DEVICE_ZH.md) · [Rust 四子细胞](organ_bridge/README_ZH.md) · [可恢复索引](closed_consumer/README_ZH.md)|11 条合成草稿与 6 次回退。未安装应用，未写入个人记录|

保留文件中每项实验各自的锁、环境与时间边界。额外复验需要对应公开数据和原仓的固定 Git 对象。复核旧权重请使用原版本，不要跳过摘要检查。新增研究结果不覆盖原指标。
