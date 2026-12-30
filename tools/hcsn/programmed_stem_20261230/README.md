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
|能否理解新请求|[七类意图](intent/README_ZH.md) · [手写 Transformer](intent_control/README_ZH.md) · [局部编辑](intent_field/README_ZH.md) · [多轮槽位](task_memory/README_ZH.md)|13,765 条上编辑后最高 13,004，作品类退步。槽位记忆依赖上游解析|
|能否保持并撤回|[七职责与参数场](FIELD_ZH.md) · [隔离候选](direct_owner/README_ZH.md) · [反馈交接](feedback_handoff/README_ZH.md)|需可信宿主、同序输入和独立复查，不能撤销已发生的外部效果|
|能否持续自我改进|[跨仓](OCTOBER_TRANSFER_ZH.md) · [延迟反馈](delayed/README_ZH.md) · [收益分摊](credit_assignment/README.md) · [跨域风险](disagreement/README.md)|跨来源、逐代、强固定对照均有失败，不能自动晋级|
|能否操作真实应用|[Android](ANDROID_ZH.md) · [隔离表单](live_form/README_ZH.md) · [输出回读](OUTPUT_TASK_CHECK.json)|推理与数字编码已跑。隔离表单 8/10，手机应用及第三方宿主未验证|

保留文件中每项实验各自的锁、环境与时间边界。额外复验需要对应公开数据和原仓的固定 Git 对象。复核旧权重请使用原版本，不要跳过摘要检查。新增研究结果不覆盖原指标。
