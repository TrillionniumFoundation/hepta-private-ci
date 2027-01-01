# Stage A 保存件独立复核与二维投影：未执行源码包

本包的目的，是把已保存的两组 α=0 阴性结果定位到原保护条件，并研究同一两参数域的连续可行边界。它不再训练、不再调用 filter 或评分器，也不生成实际权重候选。所有新有理运算和夹具运行仍为 **0**；Root 审读、独立源审及新的运行绑定完成后才能派发一次。

输入固定为原 Stage A v2 ZIP，748086 B，SHA256 `6c747e1ead028d99149c8f07c973f98a334c51864f9c63efcbbf62f9bc74935e`。原 30 个成员、9 个 TRAIN 数据原件和已有源/冻结/准入记录均保留。原外部链 exit3 不能被新审计改成0；该链错误使用的 release 字段和实际 provider COLLECTED/compute 状态由 Root/HIA 另行核定。这里仅核包内证据、输入来源及新运行自己的真实终态。

## 三个独立层次

1. `saved_stage_a_audit.py` 从原 IEEE 字与 JSON 中的已保存特征重建 740 条半平面和 708 条 48 列锚点 margin。它不导入原 `two_parameter_contract.py`。原始 384 TRAIN 行中的 label/latent 字段会被 JSON 词法解析，但完全不用于约束、选择或评价。354 行是 TRAIN 中的重叠保护条件，不是 holdout。
2. `planner_checks.py` 运行 42 个固定合成例。预期结果来自手写的小型代数与 IEEE 位关系；被测代码不生成自己的预期。涉及 F32 的例只使用固定合成数值，实际 TRAIN 参数不送进 word proposal。
3. 对每组已独立核对的原 370 条约束，仅调用一次原字保留的 `exact_affine_planner.project_lexicographic`。它先最小化 α，再最小化 γ。新 checker 重新检查全部原约束，并用活动原行的非负组合证明 α 下界和固定 α 后的 γ 下界，不复制第二套完整 Fourier–Motzkin 求解。

## 阴性结果如何定位

α=0 仅固定一条直线。每个 lower/upper 达到者都记录原半平面名称、原保护行 index/row_id/role、是否属于原两条 wrong-sign 保护；另外明确原 parent 预算、非负系数和参数域三类。若存在常数矛盾，返回一条支持；否则在 lower>upper 时返回两条支持及严格负常数。组合的 α 系数仍完整保存，不能把限制在 α=0 的反证冒充整个二维域的 Farkas 反证。

原 (α,γ)=(1,mean(a)) 已保存并经新 checker 再核为可行点。因此完整二维域非空。若实际 planner 返回全域不可行，新运行必须失败，不能把它当新的阴性发现。连续 lexmin 处的全部活动约束及证明支持也映射到原行角色。

## 保留的物理边界

固定原 old24，原 zero-q parent 为预算锚，原两行加权 L1≤4。a'_h=γ+α(a_h−mean(a))，研究域 α∈[0,1]、γ≥0、各 a'_h≥0。本包的实际投影不调用 `propose_primary_words`、不写 NPZ 或 checkpoint。连续点经 F32 舍入可能离开这个仿射族；物理候选、原浮点评分包络、严格 action margin 及完整消费链均未准入。required margin=0 也不等于严格动作保持。

这既不优化 Brier/NLL，也不优化金融 NDU。不能依据二维可行点宣布能力收益；不能依据 α=0 排除宣布所有直接编辑无效。原 64 个已暴露流和1536评价面板均不读入。

## 有限运行与失败

`PROTOCOL.json` 固定单 CPU、512 MiB、CPU40/42秒，40秒工作界，48秒成功界，49秒 CPython alarm。Root 必须另绑真实的55秒外部 timeout及1秒强制清理，并置于60秒实际 provider/H 合同内。Python signal不是OS硬墙钟证明。正常 Colab 私有输入路径优先，原私有 ZIP 必须经真实 manifest 传入，不能嵌入公开 source。

`run_once.py` 是单进程，无子任务、模型或 SDK。所有 source/runtime/review/admission 与原 ZIP 先核定，然后 create-only `actual_once` 和 intent，才装载算术模块。逐夹具、逐 stem 保存 fsync/readback 前缀；无自动重试。若硬终止来不及写 ZIP，仍必须收集 raw `actual_once`、stdout/stderr及外部终态。内部 intended_exit 不替代真实进程返回。

整个执行只产生解析诊断和保存件复核。`CONFIG.template.json`、`ROOT_ADMISSION.template.json` 和外部请求是待 Root 绑定的草稿，不授予执行权限。
