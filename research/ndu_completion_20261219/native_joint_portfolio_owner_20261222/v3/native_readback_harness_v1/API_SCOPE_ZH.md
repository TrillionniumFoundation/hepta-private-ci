# source-derived packet → 实际 Native 对象：可执行接口与范围

已核读 ca4bf923d0be4ce3679f4a067134b1d0a81513c3 的 public exports 和具体实现。调用所需接口均跨 crate 公开，当前没有可见性阻塞。
本目录只冻结外部 harness 源码与预算；尚未编译、导入自有 Python 模块或执行 Native。原 finalized sources 与既有 Rust tests 均保持不动。

## 实际构造及读回路径

core 通过实际 codex-hepta-bellman-operator 路径依赖调用 FrozenJointEntropicTargetV1::new。
每一项用实际 continuation_value 读回并比较 to_bits；所有 F64 数据从原始 16 位十六进制位串传递，无十进制重舍入。
target 的 digest 字段私有，没有假定不存在的 getter。实际 evaluate_joint_entropic 的返回值 JointEntropicEstimateV1 公开 target_digest、target_id、contract_digest 和 eta。
因此用实际 fit_joint_transition_model 构造一个明确声明的单原子 synthetic probe：reward=0，next_state=mp1.terminal，count=1，再由公开 evaluate 接口读取实际目标摘要。
该 probe 的 state/action ID 专门使用 readback.probe.*，不冒充 root 的合法生成动作；不实例化 Host、不收费、不派发 backend。
probe 的 numerical_error_bound 与 population_error_bound 仍应为 None。零值点例只是该 probe 的功能核验，绝非一般 Native F64 算子的误差证书。

state_id 通过实际 codex-hepta-agentd 公共 re-export 调用 joint_portfolio_state_id_v1 和 joint_portfolio_action_id_v1。
Config、Snapshot、Policy、Phase、Modality 使用实际 codex-hepta-ndu 导出的公共类型；构造实际 Session::new 以读回根初始状态。
这里不复制原生 SHA framing、不 include! 原生实现，也不从 Debug 字符串挖私有字段。shared/wire.rs 只是本 harness 的有界 ASCII 数据读取器。

## 固定输入与预定检查

INPUT_PINS.json 绑定已完成 DAG 实验的六份实际 FROZEN_CONTINUATION.json；六份原件均已完整 H 回读。不会重建 fixture 或再求解 Bellman。
producer RESULT.json 为 12762 字节、SHA256 0854ed4573296160f79a70cd3530a64eb474c83ec73087a55b28ca65a706e963。
预定 core：六次有效目标构造，共 109 项 continuation 原字值；第一案例另检查逆序构造摘要一致。
第一案例的四个实际 constructor 负例固定为重复 entry、eta=0、非有限 continuation、零 reward-contract digest，分别匹配公开错误枚举。
预定总计 11 次 constructor 调用、6 次单原子 probe fit、7 次 probe evaluate；不是完整图模型拟合。
预定 state_id：六个实际初始 Session、103 个 Ready state-id、30 个 action-id；零 owner.choose、零实际神经执行。

## 不混同的合同边界

FrozenJointEntropicTargetV1::new 本身不要求 terminal=0；Host 构造器才有该要求。本 harness 另严格检查已有 packet 的 terminal +0.0，不伪称 Native target constructor 会拒绝非零 terminal。
Ready state-id 相符只验证结构字节编码和状态身份，不证明 latent 是真实神经输出，也不证明 state 对真实环境充分。
原 packet 的 native_*_verified=false 是创建时的历史事实，保持原件不变；新运行结果以 sidecar receipt 绑定原 packet SHA，记录这次实际读回。
只有 core 与 state_id 的相应阶段都真实完成，才可报告这六份固定输入的原生对象/身份兼容性已经验证。
完整联合图模型实际 materialization/readback、一般 F64 误差、1e-12 选择阈值、precharge 最优准入、deadline/receipt 和真实 backend 继续另计。
原 Adaptive 的点平局仍按已执行 v1 协议 unresolved；本 harness 不改 tie 规则或源结果。

## 编译方面的真实限制

target core 的依赖面较小；state-id 的实际函数位于 agentd，后者还依赖 app-server 等完整原生组件。两个外部 Cargo workspace 分开，使后者的依赖阻塞不会被误记为前者成功。
必须有完整、干净且 HEAD 固定为 ca4bf923 的 Native checkout；delivery_v3/final_source 是部分文件，不能拿它冒充可编译完整 workspace。
路径依赖保留实际 crate；外部 manifest 复制固定根 Cargo.toml 的 patch 声明并只替换路径前缀，以保留原依赖来源。
缺少已安装 Rust 1.96.0、离线缓存、锁文件一致性或编译资源时，结果保持 blocked；不临时改依赖版本、私有可见性或原始源码。
完整源码身份与所读 public export 文件列于 SOURCE_BINDINGS.json，实际构造和摘要路径可直接对照原生文件审阅。
