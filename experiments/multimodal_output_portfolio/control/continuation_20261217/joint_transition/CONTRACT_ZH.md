# 保留经验联合转移的最小兼容增量

## 状态与固定基线

本包是可审阅 Rust 源码候选，尚未编译、运行 Rust 测试或执行格式化。实际 PATH 查询中 rustc、cargo、rustfmt、just 均不可解析；未用替代实现冒充 Rust 验证。
只读检查的 research 基线为 581d80327ae75eeaaa6fc7c5e738666303814c2e，固定 main 为 1c9bba2f4add855f5f47bde99d340bad3b7ab731。
两者 world_model.rs、lib.rs、work_control.rs、Cargo.toml 的完整 blob SHA 均相同，身份见 PATCH_BASELINE.json。
已读根 AGENTS.md（faa57cc0db48123e1011f1eb47692cd3bbbcfc3a）；codex-rs、hepta-bellman-operator、其 src 下的同名指令文件均返回 404。
改动为独立 private joint_world_model 模块、专属 sibling tests，以及 lib.rs 的 8 行显式导出接线；旧均值/边缘 API、Cargo 与 Bazel 配置保持原字节。

## 输入、输出与真实语义

沿用 WorldModelSampleV1，不修改其字段。输入仍是 caller 提供的 sample_id、state_id、action_id、next_state_id、FixedQ32 outcome、evidence_digest。
新增 fit_joint_transition_model、fit_joint_transition_model_controlled_v1、predict_joint_transition 三个函数，另导出 source、atom、model、prediction 四种类型。
按 (state_id, action_id) 分组；只有 (next_state_id, outcome.raw()) 完全相同的观测才合并为一个 atom。
一个 atom 保留原始 outcome、next_state、count 以及全部 (sample_id,evidence_digest)；没有取 outcome 均值、按 next_state 单独合并或做 outcome 分箱。
source 依 sample_id 排序，atom 依 (next_state_id, 有符号 outcome.raw()) 排序，各 state/action 组依稳定 ID 排序。
未知 state/action 返回 UnsupportedStateAction，不跨动作借样本，不外推。

精确经验概率是 count/sample_count。ProbabilityQ32 是另一个明确的有限精度表示：先取 floor(count·2^32/N)，按余数降序分配剩余单位，余数并列按 atom 顺序。
该表示总质量精确为 2^32，每个 atom 与 count/N 的概率误差严格小于 2^-32；count 与 N 始终保留，消费者可以选择精确有理质量。
合并只统计不同 sample/evidence 身份下的重复观测值；重复 sample_id 或复用同一 evidence_digest 仍整体拒绝，不能增大有效样本数。
拟合后的 model 字段私有；query 返回独立克隆的检查值，调用方修改这份输出不会改变模型。输出恒为 synthetic=true、AuthorityPosture::DENY_ALL。

## 身份、拒绝与资源边界

estimate 摘要绑定 state/action、总数、顺序化 atom、raw outcome、count、Q32 概率及每个 source 的原身份。
model 摘要绑定 model_id、dataset_digest 和顺序化 estimate 摘要；输入排列不改变摘要，配对/来源/数据集身份改变会改变相应摘要。
摘要是内容身份，不是 owner 签名、源记录读取、真实来源授权或目标一致性验证。本增量不声称修复 dataset receipt 到数值字段的 owner 推导链。
上限是 16,384 条输入、每个 state/action 1,024 个联合 atoms；state/action 数由输入总数上限约束。StableId 原类型上限为 128 B。
超过联合 support 上限返回既有 BranchLimit，拒绝整个 fit，不裁剪或偷偷把不同 outcome 合并；EmptyDataset、空 digest、重复身份和范围外 outcome 同样拒绝。
controlled 版本使用已有 WorkControlV1，逻辑工作单位为已准入 sample 数加已开始/完成的 group 数，不是 CPU 指令计量。
检查发生于入口、逐 sample、每 group 前后及最终 model 摘要后；排序、单组有限处理仍是有上限的协作检查段。它不等于进程 CPU/内存硬限额。
普通版本仍有相同容量上限但没有 deadline/cancellation；没有把上限扩大到旧 qualification 的 65,536 条。

## 与 entropic critic 和有限行参考实现的连接

只有目标合同确认 outcome 的单位与语义就是相应节点的 r、状态足以计算 continuation C、terminal/completion 已由真实状态正确确定时，才能使用 atom 上的 X=outcome+C(next_state)。
该联合行避免先求 outcome 均值再配 next-state 边缘导致的风险值丢失；它仍只是经验 law，不是总体 law 校准或 critic 误差界。
输入没有 W、duration、clock、cost、reset 或 terminal 字段；本 API 不补零、不推断，也不把 next_state 名字当 terminal 标记。
因此它不能直接满足一般 g_z 或随机持有时长的 canonical NDU 求值合同；本包也不计算 exp、log、NDU、梯度或最优动作。
若连接只接受二进制概率精确和为 1 的 Python 参考实现，Q32 raw/2^32 可精确表示为 F64，且其有理和为 1；但采用的是 Q32 投影 law。
不能把 N=3 的 count/N 独立转成 float 后冒称仍为精确经验 law；Q32 投影与经验质量的差须另列，不能隐式归一化后把误差写零。
当前 Python 参考上限为 256 atoms，而此 Rust API 每组允许 1,024 atoms；未来适配器须明确拒绝超限或另立受控扩容，不能静默截断联合 support。

## 必要测试及待执行门

六项 Rust 测试已随包准备，当前全部为待执行，未计入任何科学成果：

1. 相同 outcome 均值与 next-state 边缘，交叉配对使 X 从 ±1 变成恒 0；断言完整派生 law 不同，并保留旧 API 的相同统计量。
2. 相同 joint atom 重复观测合并、全部 source 有序保留、三个相等质量的余数并列确定；反序输入与 controlled 入口在恰好足够的工作预算下得到同一完整模型。
3. 已支持的不同 state/action 不混合 atoms；同样观测换 dataset_digest 时 law 不变而模型身份改变。
4. 复用 evidence（包括跨动作）、重复 sample、未知组合及非法 outcome 都拒绝。
5. 同 next_state 下 1,025 个不同 outcome 必须整体拒绝，捕捉以边缘压缩绕过联合 support 上限的错误。
6. 逐 group 工作预算不足以及已取消的控制句柄必须按实际原因拒绝。

测试使用该 crate 既有 std assert_eq 风格；其 Cargo.toml 没有 pretty_assertions，未为断言格式新增依赖/锁文件。
在完整合法仓库与工具链上应先执行 just test -p codex-hepta-bellman-operator，再按根 AGENTS 执行 just fmt；不直接调用 cargo test。
本地只做原字节/摘要核对、补丁重建与静态阅读，不能替代上述执行门。root 发布前应核 lib.rs 的 base SHA，并保留并行分支变化。
本增量针对预测表示丢失 outcome/next_state 配对这一局部缺口，发布、编译及测试通过前不记为运行闭合；owner 接线、总体 joint law、自然收益、四模态 encoder/decoder 和一般 NDU 仍未闭合。
