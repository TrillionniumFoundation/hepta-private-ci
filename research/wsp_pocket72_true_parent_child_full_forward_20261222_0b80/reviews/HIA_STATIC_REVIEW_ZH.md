# 真父72／当前子72完整前向源码独立静态审阅

## 结论与身份

已读 controller、science、capture、paired-quality、profile、两种 cell、I/O、admission、stager 以及准备器的完整相关路径。未发现执行前源码阻断。20个科学源与3个 controller 源均逐项匹配当前协议；15个 upstream/model 模块与已保存 CPU 协议的身份完全相同。确切源、协议和本次只读核验身份见 `HIA_STATIC_REVIEW_INPUT_PINS.json`。

本次0目标模块导入、0检查点或原输入载荷读取、0 Torch、0模型／前向／工程夹具执行。该结论是源码同行审阅，不代替 ROOT 对最终冻结协议、H 请求和资源准入的执行授权。

## 真父类与共同数值路径

`one_arm` 对 parent 使用 `TradingDecisionCell`，恢复已钉的四个真实 scorer F32 因子；对 child 使用 `ResidentDecisionCell`，恢复六个真实因子。两臂在 restore 前严格核 dtype、CPU device、shape 和完整 key 集；capture 在恢复后及72次结束时核所有参数原字 SHA。这避免把含零 ACT 增量的 Resident 图冒充未包裹 ACT 的真实父图。

父的 ACT2 是原 base Linear，子的 ACT2 是保留原 base 的 `MaskedActionLinear`；共同 encoder/scorer 路径使用相同冻结源和原 RowLoRA 算序，没有把因子先合并为新权重再前向。父类 restore 后没有重置 `parent_effective`，但本事件明确不调用 `norm_report`，因此不会把该未更新参考误报为实际父范数。

每臂重新 `load_verified_laya`，固定 parent 后 child。单臂函数只返回元数据及 cell/raw 弱引用，所有 hooks 在 finally 移除；函数返回后 `gc.collect`，两个弱引用均死亡才允许继续。没有将弱引用死亡解释成底层 allocator/RSS 完全释放。全局2/1线程设置和 interop setter只调用一次；两臂前后独立观察并严格比较同 CPU profile。父少两个浮点 Parameter、264B 的显式差异与 ACT 的 `[1,64]`、`[2,1]` 因子吻合。

## 九通道与固定调用数量

每次观测为 scorer1_input、scorer3_input、pre_layernorm_markers 各 `[1,7,768]`；act_input `[1,772]`；**act2_input `[1,256]`**；price_logits、raw_price_probs 各 `[1,7]`；action_logits `[1,2]`；encoder_cls_and_markers `[1,8,768]`。ACT2 hook 装在两臂各自的外层 ACT2 模块，因此父和子都观察原256维输入，不是子 adapter 选取的64维片段。

真实 caller、return、encoder/scorer/ACT hooks、observer、额外softmax 分别计数。每臂72，合计144完整前向和144派生softmax，无 warmup、失败后重做或额外候选；1296原F32文件、13,430,016B 与协议轴一致。输入严格从原五份张量恢复，qtype为0、七个标记有效，不分词、不重选行。

## 标签时序及暴露范围

准备器从既有 receipt 原字提取标签，核原 index/manifest/receipt 与输入描述；前向计划只含 index、role 和五个张量描述，标签单独保存。controller 不把标签列入前向 private_files 预读列表，针对确切 LABELS 路径的 open gate 保持关闭。

两臂全部原始输出先写出。science 逐份完整读回1296文件、检查有限值，写manifest及seal并fsync。controller再独立核seal、1296个唯一名字/arm/index/channel/extent和全部原始字节SHA，目录fsync后才开标签并读取一次。最终标签完整性后核是已经开放后的第二次读，source分别记账，不能把全部事件标签读取次数描述为一次。

PRICE只按原32个开发标签评分；ACT只按原40个已选择guard标签、20/20原父正确性定义评分，不根据新CPU父输出重定义目标。历史 candidate manifests 在模型前为谱系验证而解析，准备器也已接触原receipt标签。协议明确 `experiment_blind_to_all_previous_metadata_claimed=false`；正确说法是此模型执行进程的独立标签文件延迟开放，不能称整个实验从未见过标签或成为新holdout。

## 资源、失败及结论边界

2CPU、6GiB真实自身cgroup、祖先余量和8GiB host available门在模型前核；AS8GiB、CPU900/901、alarm600和H630形成固定外层范围。相同进程内两臂及全部文件/基座/冻结参数hash、profile、质量后处理都计入成本。`science.main` 正常return不等于成功，controller另核真实144计数、两臂释放、numeric gate、标签读和全部后核。上游216份逐字比较任何失败都会使最终事件失败，不以质量分数覆盖。

scientific-output 普通30MiB、含失败32MiB为写前累计门；ZIP32MiB与整个event72MiB明确是后验验收，后者先70MiB库存并预留两个1MiB controller文件；不能写成全目录实时硬配额。Python audit禁止网络/子进程并不等于 native-code sandbox。最终必须同时保存原H durable终态、完整结果与fsync/flush后的成本，源码审阅不能提前确认它们。

比较的是固定72个已暴露输入上的共同CPU数值时代，非历史ROCm数值等价或新泛化证据。W1/W3与ACT同时变化，不能把父子差异唯一归因于ACT adapter；raw PRICE/ACT也不等于V3校准、runtime许可或财务NDU改善。上述限制在当前源码及协议中已保留。
