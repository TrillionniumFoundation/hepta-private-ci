# Direct-stem 版本修复的可观测资格方案 V1

状态：SOURCE_ONLY，尚未实现／执行本计划的 scientific runner；下面是固定、可实施的最小验收范围，不是已经成功的结果。现有旧 qualify.py、session 协议及 HIA 长资格不重跑、不换 pin。

## 输入和资源

新构造仅 preset=smoke：2 layers、width64、input_dim32、7 个 dim4 MSE probe head。独立公式要求 37,212 个 F32 参数、32 个参数 Tensor、16 个 Linear 模块、0 buffer；固定赋值程序不训练、不采样权重。

候选实际环境拟 Python3.12.3 / Torch2.9.1+cpu、CPU F32，1 affinity CPU、Torch1/interop1、AS16GiB。预算拟内部120s、全科学树180s、外作业300s；H MemoryMax请求2GiB与实际 cgroup 回读分别报告。执行前须由 root/runtime 用实际环境与最终 RUN 冻结；该计划本身不授权运行。

数值输入固定 C-order [2,5,32]：第 i 个元素为 ((i mod 17)-8)/8，i=0..319，精确可表示 F32。初态 layer l、component c、batch b、coordinate j 使用 (((j+3*l+5*b+7*c) mod 17)/16)，全部 [0,1]。这是明确的数值接口练习，不是自然模型质量实验。

legacy 输入必须是真实旧 manifest 的已冻结字节与身份，且声明原 compiler=3561face…/model=ae37…。只有 manifest 时只做声明检查；仅完整旧归档实际可用时才做 payload 核验。不能用新工件改标签来替代真实旧工件，也不能把缺失门算通过。

## 固定的加载、状态、导出链

1. 对 candidate/current dependency 和所有原 history 全文件 SHA 做执行前后核验；profile id/schema/compiler/profile-definition/config/model 任一不匹配即在 Torch 入口前拒绝。未知任意 caller hash 不受支持。
2. 在全新目录实际 build(smoke, chunk_mib=1)。独立枚举参数名、shape、owner、category、assignment、dtype、数量、payload digest；readback 全 chunk。保存构造原 receipt。
3. 真实 load_direct_stem：meta 构造→CPU to_empty→全部赋值。逐参数与 CheckpointReader 原 F32 bytes 比较；不是只看 counts。检查无 grad/buffer、全部 assigned、RNG 前后相同，保留 source/profile/manifest 和实际环境。
4. 六次模型 root 调用固定为：完整 sequential(5)、完整 parallel(5)、sequential prefix(2)、新进程恢复 suffix(3)、同输入 cold reload sequential(5)、参数导出并再次 cold reload sequential(5)。每次 batch2；总 50 batch-token、96 Linear root 调用、1,830,400 dense MAC、6,400 cell coordinate updates。所有调用均留实际 hook 计数，不以公式替代观测。
5. prefix 的 b/ready 每层各 [2,64]；通过原 session_state_v1 保存为两个 [2,2,64] F32 数组，绑定新的 manifest/consumer/numerical profile，next_event_index=2。fresh 进程只得到模型工件、该 snapshot 和预定 suffix；不能重新读取／重放 prefix 来伪造恢复。读回 state bytes 必须逐字相等。
6. 导出实际已加载且未修改的参数到独立新目录：fill 从真实 model parameter 读取，不再次调用 DCT 公式；TensorSpec 沿原布局，原 construction 声明来源保持外部 predecessor receipt。逐 Tensor payload hash 与源工件完全相等；再经新 consumer 重载并对 output/state 检查。
7. 每次 raw outputs 保留 hidden、七 heads、逐层终态与真实参数／输入身份。原 checkpoint 和 state snapshot 不允许原地覆盖。

## 预定数值门

参数、导出 payload、snapshot 读回、同环境同算法 cold reload outputs/state 要逐字相等。sequential/parallel 与 prefix+suffix 对全序列 outputs/state 使用原 close_report 默认 atol=2e-4、rtol=2e-5；同时完整公开每项误差，不仅布尔值。这是接口回归容差，不是舍入证明或跨 profile 位级等价。

每个 state 值须 finite 且处于 [-3e-6,1+3e-6]；真正 snapshot 写入仍遵守原严格 [0,1] 检查，不能先 clamp 使之通过。输出域界按原实际 row-L1 证明与独立 measured error 报告。任一超界或弱效果原样失败，不更换输入。

旧 ae37 与新 3e9 的数值差异不作为“必须位级相同”的门；只有两份原源、真实相同参数、相同事件与环境都可用时，才允许另冻跨 profile 诊断。当前默认计划不重建缺失旧上游或冒充此对照。

## 拒绝和失败证据

固定拒绝类别：未知 schema、schema/profile 冲突、V1 compiler 错、V2 compiler 错、profile-definition SHA 错、config 源错、model 源错、Tensor name/shape/dtype/layout 错、V1 在 V2 执行门的明确拒绝、state manifest/consumer/profile/generation/cursor 错。每类用独立副本，源、归档和真实 meter 前后比较；负例不能进入 Torch root 或 FFI。精确案数须在独立 runner 最终源码审时冻结，不能把此类别清单说成已执行计数。

旧 manifest 检查成功只表示布局／声明核验，payload 不存在时报告 false/unknown，execution_admitted 始终 false。只有全字节核验函数才可报告 artifact_all_bytes_verified=true。

失败、超时、无旧原件、源不兼容和原件写入失败分别保留，不把缺失证据改成通过。每阶段先保存实际产生的参数／state／输出与小型记录，再判最终门；整树停止后才归档；源／输入前后 pin、stdout/stderr、实际资源、原 exception 和残件均留存。涉及标准库声明检查与真正 Torch 数值门的结果分列。

HIA comparison 是第二项独立后继：只有 exact native/profile 原件和新 comparison 源资格冻结后，才允许执行原数值阈值下的 new-profile 比较。它不在上述六次模型调用预算中，也不能用 standalone affine 成功替代完整 direct-stem 验收。
