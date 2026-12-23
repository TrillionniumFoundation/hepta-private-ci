# 自然三臂结果的预先固定比较接口

本目录只比较原协议已经规定的 `plain`、`phase_fixed`、`phase_trainable` 三臂。它不改变四轮训练、实际输出接受门槛、最终 checkpoint、原费用或任何科学源文件。当前实现和合成资格在读取真实自然 bank 或自然训练结果之前完成；真实结果必须由根执行者另行明确放行。

## 1. 固定报告哪些差值

六个差值按以下顺序全部保留：

|角色|左侧减右侧|
|---|---|
|次要|trainable 最终 eval CE − plain 最终 eval CE|
|主要|trainable 最终 eval CE − fixed 最终 eval CE|
|次要|fixed 最终 eval CE − plain 最终 eval CE|
|臂内|plain 最终 eval CE − plain 初始 eval CE|
|臂内|fixed 最终 eval CE − fixed 初始 eval CE|
|臂内|trainable 最终 eval CE − trainable 初始 eval CE|

每项 CE 都对应原来的八个 eval context 的均匀混合：584 个正质量叶子、整数总质量 8192、风险参数 1。不会把八个 context 的 CE 取平均，也不会把三臂当作独立复制。此固定小 cohort 不生成总体置信区间或全局最优性结论。

同一个输出中保留原始 joint (G)、text/image/audio/video 四个质量、原费用、mean reward、平均深度、无效或空文本比例及文本字节数。另从完整树的原整数质量精确推得深度 0/1/2 的分布、根 STOP、一次精修后 STOP、任一显式 STOP 的份额；深度 2 为预算结束，不另计为显式 STOP。六个差值均同时保留这些量的精确有理数差。

因此，减少精修费用、改善某种内容质量、改善风险敏感的整条收益分布是可以分别观察的结果。正 CE 差不自动说明 (G) 或每个模态质量上升。脚本检验的确定恒等式是 (E[G]-E[\mathrm{fee}]=E[\mathrm{reward}])，没有把 CE 分解成均值之差。

## 2. 从原 Q32 区间得到未量化差界

对于已经固定的实际序列化输出和整数策略 law，令 (R) 为原有理数 reward，\(\widehat R\) 为 nearest-even Q32 值。原协议给出

\[
 |R-\widehat R|\le\delta=2^{-33}.
\]

对任何固定概率 law，风险参数为 1 的算子

\[
 \operatorname{CE}(R)=-\log E[e^{-R}]
\]

单调且满足平移等变性：\(\operatorname{CE}(R+c)=\operatorname{CE}(R)+c\)。由逐叶不等式 \(\widehat R-\delta\le R\le\widehat R+\delta\)，立即得到 \(|\operatorname{CE}(R)-\operatorname{CE}(\widehat R)|\le\delta\)。该结论不要求两策略共享同一输出 law。

设两个策略各自原始、已经独立核验的 Q32 CE 区间为 \([L_A,U_A]\)、\([L_B,U_B]\)。则真实序列化、未量化的差满足

\[
 \operatorname{CE}(R_A)-\operatorname{CE}(R_B)
 \in [L_A-U_B-2^{-32},\ U_A-L_B+2^{-32}].
\]

脚本只用 `Fraction` 做此运算。下端严格大于 0 才标 `strictly_positive`；上端严格小于 0 才标 `strictly_negative`；其余标 `zero_in_enclosure`，包括端点等于 0 的情况。即使两侧原 law 字节相同，也不事后改变公式；原 law 相同另列字段。

这里的“未量化”只去掉 terminal reward 的 Q32 舍入。它不去掉已经执行的 F32 参数、实际 codec、序列化字节、16 格整数动作 law 或原费用，也不声称等同于未离散化的理想神经控制问题。

## 3. 请求、原件和初值的约束

训练前需要完成 train-only pilot、取得其独立审计和两个初值 seal。随后一次冻结三臂的原 config/build/entry/core/input/environment/initial seals 以及三个不同的 request ID。所有三请求必须在任一训练请求派发前冻结；四轮训练完成后才首次打开 eval 的顺序仍由原 worker 和完整独立审计约束。运行期间不因其它臂的结果更换请求、参数或规则。

比较器要求外部给出 request-freeze 文件 SHA 和 completed-inputs 文件 SHA。后者必须列出每臂原独立审计 JSON、完整科学 ZIP、原 config、build receipt、原 request record、原 terminal record 的绝对路径、字节数和 SHA。所有文件为常规单链接、规范路径；原件完整哈希、打开期间身份和结束后的文件身份均检查。

原独立审计必须由冻结的 11 模块 reader 完成，必须 `passed=true`，且绑定同一个完整 ZIP 和同一个原科学源、295 文件 bank、环境。比较器再次完整核验 ZIP SHA/CRC/manifest、保留源和 execution identity，然后重绑七个 batch、五个 checkpoint、四个 gradient/decision 的原身份。媒体重新解码、区间超越函数计算、梯度或模型执行不会在此重复；这些核验继承自同字节的通过审计。

外部 runtime receipt 的 JSON 字段位置通过 prospective JSON pointer 明确固定。v2 请求冻结明确使用两份分别 SHA 绑定的原件：`request_record` 是原 execute CLI JSON，提供 request ID 和 native job ID；`terminal_record` 是原 native status JSON，提供原九项 terminal 身份/状态，并直接从 `/dispatched_at` 读取 Unix 秒数。比较器将三请求与原 ZIP 保存的 native job/payload/endpoint/kernel/session 身份相连，要求成功且进程已停止。不会把 plan 的 `created_at` 或外层操作时间当作实际派发时刻，也不构造一份冒充原生记录的组合收据。

派发值必须是解析后的有限 JSON `int` 或 `float`，拒绝 bool、字符串及非有限值；它通过 `Fraction` 转为精确比值。freeze 的 UTC 文本最多六位小数，按整日、整秒和微秒转换为有理数，两者直接比较，允许相等。此精确性针对解析所得整数或 binary64 浮点数，不声称原 JSON 十进制词法数已按任意精度有理数解释；没有额外的浮点 timestamp、UTC 舍入或截断。输出保留原 parsed 数值及双方精确比值。仅凭文件哈希、声明和时钟读数无法证明历史上不存在未记录的 eval，也不能证明主机时钟绝对真实；必须保留这项范围。

三臂的全部 827123 个 base 初始 F32 words 必须逐字节相同；fixed 与 trainable 的完整 base 加 24 个 body words 也必须逐字节相同，且符合 pilot seals。这个条件由原 `audit_state.compare_initial_checkpoints` 实际检查，不靠“随机种子相同”的声明。

另比较 fixed/trainable 初始 train 八棵和初始 eval 八棵完整树的原始身份。若有差异，所有六个描述性比较仍保留，并设置 `controlled_initial_phase_law_qualification=false`；不能把结果单独归因于允许 body 训练。plain 与 phase 的初始函数不同，本协议从未要求它们的初始输出 law 相同。

所有七个 batch 都检查原 context 顺序和四个 target 原件 SHA 与同一臂/其它臂的对应 train/eval cohort 一致。比较阶段不需要打开 bank 的目标或 encoder 向量，也不新增样本筛选。

## 4. 成本和参数变化

每臂完整保留四个原接受/拒绝决定、最终实际保留 checkpoint、初始到最终的 base/body F32 word 改变数，以及实际全流程 wall、CPU、RSS、各 batch wall、四次 gradient、四次 projection/checkpoint 时间。signed zero 的位变化也计入 word 改变数；该数不是优化器或导数的重演。

原 `whole_scientific_seconds` 从生成的 `ENTRY.py` 中 `STARTED` 起计，在源解包、导入和准入之前开始，到科学工作后的身份 postcheck 结束；并非从 `run_worker.run` 调用时开始。它包含期间的模型、codec、计分和存证操作，不包含其后最终科学 ZIP 封包和 provider collection。`CPU_seconds` 则直接取 `RUSAGE_SELF` 的进程累计 user 加 system CPU，没有减去入口基线，因此还可能包含 `ENTRY.py STARTED` 以前的进程启动和 bootstrap CPU。两个计时量的起点不同。原 stage 计时也包含各自范围内的序列化/存储，不能解释为纯内核时间。

额外列出原调用计数，以及从固定四步 phase profile 推得的 forward 原语工作量：每 row 256 次 cell RHS、288 次标量 channel、64 次 cell RK4 substep 和 80 affine MAC。实际树与训练 soft tree 分列，phase VJP 原语数不声称已独立计量。这些是源所蕴含的计数，不是测得的 wall。

原 utility fee **没有包含额外 phase 计算**。相同数据和四轮更新并不意味着相同计算量；不按结果补加新费用，也不从这些单次计时声称端到端训练加速。

## 5. 调用与文件格式

执行入口只依赖 Python 标准库和旁边已经冻结的 11 个 reader 源文件。调用前由根执行者明确授权：

```bash
python compare.py \
  --request-freeze /absolute/private/REQUEST_FREEZE.json \
  --request-freeze-sha256 FREEZE_SHA256 \
  --results /absolute/private/COMPLETED_INPUTS.json \
  --results-sha256 COMPLETED_INPUTS_SHA256 \
  --source-manifest-sha256 COMPARISON_SOURCE_MANIFEST_SHA256 \
  --output /absolute/private/new_comparison_directory
```

`comparison_inputs.validate_freeze` 和 `validate_results` 给出严格字段模式。冻结 schema 为 `natural-phase-three-arm-request-freeze-v2`；completed-inputs 仍为 v1，因为原件描述符未增减。`qualify_comparison.synthetic_freeze` 是显式标为 `SYNTHETIC_ONLY` 的示例，不能冒充真实请求。`runtime_pointer_maps.request` 仅含 `request_id/job_id`，`terminal` 仍含 `job_id/payload_sha256/endpoint/kernel_id/session_id/state/exit_code/execution_stopped/process_group_alive`。新增 `dispatch` 必须完整等于 `{"record":"terminal_record","pointer":"/dispatched_at","encoding":"unix-seconds-json-number"}`。每个完成原件描述符仍恰为 `{path,bytes,sha256}`。

新目录权限 0700、文件 0600，输出为 `REQUEST.private.json`、`COMPARISON.private.json` 和完整六行 `FIXED_COMPARISONS.private.csv`。若失败，则保留完整异常和已经完成到的阶段；原件、规则及目录不会被覆盖。比较结果和原 checkpoint 均为私有，不自动公开。

## 6. 资格范围

本目录合成资格使用标准库生成的八个异质 context、人工媒体和完整尺寸的 F32 checkpoint，检查精确汇总、六个差方向、严格零边界、初值完整 words、相同 cohort、原 runtime 字段绑定、只创建输出和失败拒绝。它没有读取真实自然 bank 或结果，没有调用生产者、Torch、NumPy 或物理模型。合成接口通过不能替代未来三个真实原件的完整独立审计及此比较器的实际运行。

旧接口与完整源闭包保存于 `history/native_binding_before/`。最初的 19 项资格只绑定其当时的源，不重标为 v2 已执行；v2 合成资格和实际 pilot **原生执行元数据**接口检查各自保存首次结果。后者只读 execute/native status 两份原件，不读科学 ZIP、bank、树或质量；其测试用参考时间并非三正式请求的 prospective freeze，不据此宣称正式训练已派发或时间门已通过。

来源为本仓冻结的 `TRAINING_PROTOCOL_DRAFT.json`、21 文件原科学 snapshot、`audit_v1/NATURAL_AUDIT_SOURCE_MANIFEST.json` 及该目录 `audit_batches.py`、`audit_state.py`、`audit_schedule.py`、`audit_execution.py`。此文整理已有协议的比较接口和误差传播，不提出新的最优性定理。
