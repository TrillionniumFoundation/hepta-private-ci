# Policy-only 单轮入口与资源执行合同

状态：前瞻源码；没有 AST、import、RNG draw、训练、H 或 CI 执行。
本文件细化已冻结 ONE_ROUND_PLAN_ZH.md 的执行方式，不改变其 prompt、target、seed、
512/1024 样本、85/62 布局、η、γ、费用或唯一一步 SGD。

## 1. 精确入口与依赖

目录：`experiments/multimodal_output_portfolio/control/global_ndu_20261216/policy_only_training/`。

- `run_policy_only_round.py`：`f4bb6270d3d64887a20a66021149886129a082c5`，349行。
- `round_io.py`：`943b83f506a8e675779f417389ab141aebca1e23`，195行。
- `run_policy_only_round_bounded.py`：`600328ef2a4ac5c56ddea23293495089f2047c48`，315行。
- 两份已审 API、原 actor、gap Torch/kernel、partition utility、polynomial Torch/NumPy 共8份旧依赖，全部 Git pin 保留在两级源码闭包中。
- exact CPU lock：`neural/step_projection/ci/requirements_cpu.lock`，
  `289f1d16a94510d97255b08926dca12d01303c1f`。
  要求 CPython3.12.16、Torch2.14.1+cpu、NumPy2.4.6、Linux x86_64。

“8源”仅指原闭包。新入口/IO/监督源另计；监督器固定13个输入（8核心+入口/IO+两文档+lock），自身字节另存/前后核验，共14件执行准入对象。新 protocol、RUN manifest 以及 review 属于外部审批/归档层，不以自选 SHA 自证其已被批准。

安装使用已固定官方 CPU wheel lock 的 require-hashes/no-deps 流程；安装/下载及其报告由外层单独准入，不在实验内自动安装或重试。实验核 exact lock bytes、导入版本、CPU-only tag 和真实模块入口文件身份。版本字符串与入口文件 hash 不等于逐文件证明整个安装 wheel；安装原件仍是外部必要证据。

## 2. 一次执行次序

监督器从原源读取并验证同一批 bytes，复制到新的普通文件快照，child 只在该快照中执行。
child 对8份核心使用同次已核 bytes compile；其中旧 bridge 又独立核并编译其 initial-gap kernel。
包命名空间显式构造，没有替换已冻方法、复用 pyc 或 import 原科学训练脚本。

固定顺序为：

1. 保存源码/资源/version 记录；导入完成即检查 peak RSS 和剩余 deadline，未通过不得 draw RNG 或调用 actor。
2. 保存16/16 prompts、外部 targets、固定 ψ/初始 φ、费用/profile。
3. 从 seed2026121701 产生全部 train bases；先保存实际NPZ与PCG64前后 state，再检查数值域。非法值失败，不clip或重采。
4. 在这批512轨迹上只调用一次 proposal，保存 gradient/candidate/incumbent 和完整 train return/quality。
5. 保存 candidate 已冻结的实际字节身份与冻结62坐标相等记录，之后才创建 seed2026121702 的 heldout RNG。
6. incumbent 与 candidate 各按自己的 state/action 推进1024个相同-base world，static STOP只真实调用16次。
7. 保存完整费用、输出、比较、sources-after 与完整 artifact inventory。
   没有 certified paired numerical error bound，因此 `accepted=False` 保留；完成计算不等于部署接受或质量改善。

每个 world 调用 actor 前都有廉价 deadline/RSS 检查。整轮内部没有 epoch、参数搜索、续跑或第二步更新。

## 3. 图规模与真实调用成本

为了异常时保留逐条前缀，collector 逐 trajectory 调用冻结 actor，每次仅1个replica。
所以训练会实际调用 encoder512次；两个 stochastic evaluation arm 各1024次，static16次。
这与原可跨replica缓存encoder的离线批处理成本不同，实际调用数逐条写入，不把它登记成每prompt只算1次。

训练保留512条轨迹的 policy log-probability 图直到唯一 backward。
B14扣除init/decoder后剩10，任意可执行decision都要求能支付policy+至少2单位refine，
故每条至多3次真实policy调用，训练至多1536项 selected log probability。
这是调用数界，不是 autograd node 数或内存上界。
旧 actor 即使 ψ 被语义冻结，仍可能为中间张量构建最终对 φ 导数为0的图；
本轮未改其源来优化这一点，也没有已测量的1GiB可运行性结论。

梯度算完后保存所有需要的 raw 值，释放 proposal 中重复的内存 histories。
两个 evaluation arm 均处于 no-grad；每臂保存后释放内存 batch再进入下一臂。
完整 traces 已写入磁盘。原权重/前向计算、backward、评分、序列化/hash都计实际300秒窗口。
逻辑部署费用与离线训练/重复encoder成本分列，不把这些费用当实测 latency/FLOPs。

## 4. 1GiB 的准确含义

本轮1GiB是 Linux child 的 `ru_maxrss` / `VmHWM` / `VmRSS` **观察验收阈值**。
它不是 `RLIMIT_AS=1GiB`，也不是自动获得的 cgroup MemoryMax。
监督器不修改继承的 RLIMIT_AS；child 与最终记录均保存其真实值。
若该环境原有AS约束使Torch import失败，保留原失败，不把相同seed调大资源后偷偷重跑。

监督器固定单CPU affinity、nice15、RLIMIT_CPU软/硬300/301秒、CORE=0及7个线程环境变量为1。
Torch内部与interop线程也明确设为1；CPU/F64且无autocast，无GPU、模型权重下载或自然素材加载。

监督器轮询child的VmRSS/VmHWM/VmSize/VmPeak，超过RSS阈值即失败并回收；
child在imports后、每world前及prompt结束/最终发布阶段也检查。
最后使用实际 child ru_maxrss 再验收，捕获轮询间发生的高峰。
这些检查可以在超限之后拒绝成功，不能保证内核从未短暂超过1GiB。
cgroup membership、可读祖先memory.max/current/peak/events另存真实观察，不据此猜测专属隔离。
若外层另外要求硬MemoryMax，必须另行配置并验证专属cgroup；当前源码不作该保证。

## 5. 全阶段 deadline 与失败

300秒从监督器读取输入之前开始，包含快照、imports、RNG、训练、两臂评估、
static STOP、全部序列化/hash、receipt初次publication。
源码始终使用同一个绝对deadline；不是把300秒重新给每个phase。
最后publication或stdout之后越界只能非0退出，消费方必须核实际终态/exit0，不能只看较早的 complete=true。

owned group在leader退出后仍检查。残留group、超时、RSS或日志观测超界均失败，
只允许从同一起点算2秒kill/reap清理，不能把清理时间当额外科学预算。
该过程不是对内核调度/文件系统的硬实时保证。

每条成功actor调用立即append一条完整JSONL，并在prompt结束fsync。
异常记录失败位置、已完成条数与原bases；若冻结actor在内部抛错，没有返回的内部trace明确不可用，
不能补造。保留全部已返回调用的前缀，不删失败world、不以成功子集计算主要结果。
RNG域错误也先保留原始抽样，不重新抽到合法值为止。

child普通 artifacts使用256MiB观察/写入准入包络；外层含source/logs的最终包络260MiB。
外层清单前总量最多256MiB，另为最终inventory和receipt各留2MiB；每份final JSON在写入前检查序列化长度，失败重写也遵守同cap。日志每流4MiB在轮询及leader退出后均核实际大小。
这些不是文件系统配额。source、snapshot、所有已产生原件、partial、stdout/stderr、actual limits、
最终inventory和receipt都保留；失败时不存在的成功结果不重建。

## 6. 调用形状与结果含义

由 root 审查冻结后，在已完成exact wheel安装的CPU解释器中，只调用一次：

`python -I -B run_policy_only_round_bounded.py --control-root FROZEN_CONTROL_ROOT --out NEW_CREATE_ONLY_RUN_DIRECTORY`

该命令当前未执行。supervisor直接调用entry，不把真实训练包装成“0科学执行”的工程fixture。
结果为四-feature teacher 的一次策略更新比较；自然全模态输出、MUNI训练、一般recursive NDU和全局参数最优均未由本轮验收。

事后85维梯度可从完整 trace/return 与固定Torch/DP字节做独立核对；
当前没有保存“原内部每world expm1 buffer被截获”的证据，也不把事后重构声明成逐位已核。
