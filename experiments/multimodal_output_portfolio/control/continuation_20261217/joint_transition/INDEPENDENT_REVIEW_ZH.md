# 有限经验联合 law Rust 增量：独立静态审阅

结论：本页所列源码/数学范围未见阻断；需要真实 Rust 构建、格式和测试后才能报告工程通过。
本审阅只读文件与计算文件哈希；没有 Rust/Cargo/rustfmt、病例、模型、H 或 Git 执行。

## 实际阅读范围与身份

根目录：publication_queue/repo_audit_v2/joint_transition_patch/。

| 文件 | 实际范围 | SHA256 |
| --- | --- | --- |
| files/.../joint_world_model.rs | 全 287 行 | 6c76444e2d5a0c7b4ba058e79a1952ffbc4c058e42bf9b06c23b3ff416a1c41d |
| files/.../joint_world_model_tests.rs | 原 197 行全文及 +6/−1 窄增量；最终 202 行 | 1f3d20e00ea7670abffb7daea9ab37823c3502007cd220a432ad115f4a5e43c7 |
| files/.../lib.rs | 相对 baseline 的全部 +8 行差分，未重读其余全文 | d8e1b06cabd58f9c22d83e1b296b1efa8e3300f3de891f897808d41e9d87748d |
| baseline/.../world_model.rs | 1–235 行；另读 digest_estimate/digest_sample 与 framing 块 | 187d835b25e81fe9b14137d3320f624e2627074aa18a90606aa36d261976bcac |
| baseline/.../work_control.rs | 全 122 行 | d938c2796e21ec0e08718fdac97189cd2b97db255ab345b0689bf5748317288d |
| baseline/.../lib.rs | 仅差分基准 | 4e692ca113c9afd0a320b96cccbd101d8502f9ca2d746dff7f7add9a5e6d5671 |

## 已核对的关键事实

1. 先按 (state_id,action_id) 分组，再只合并 (next_state_id,outcome.raw) 完全相同的行。
   因而不会再次把 outcome–next-state 配对压成均值与边缘转移。旧 V1 经验表未改。
2. source rows 先按 sample_id 排序；每 atom 保存全部 sample_id/evidence_digest，count 等于这些成员数。
   每组 sample_count 等于所有 atom count 之和，因此 count/sample_count 是保留的精确经验 law。
3. 概率 Q32 字段明确是最大余数近似。令 S=2^32，先 floor(c_i S/N)，剩余按余数降序补 1。
   同余数用 BTreeMap 原次序，即 (next_state_id,signed outcome)。每项只取 floor/ceil，最终质量恰 S。
   N≤16,384 使 c_i S≤2^46，分子、总分配和末尾求和都在 u64 域内；checked 操作保留拒绝。
4. 至多 1,024 个 joint atoms/组。即使 next_state 一样，超过 outcome 联合支持上限仍拒绝，不悄悄合并。
   全源样本上限 16,384 同时界住组数；没有把受控入口冒称旧 65,536 qualification 域。
5. model 字段私有，预测返回 clone 后的 inspection；修改公开预测不会改变拟合模型。
   输出保持 synthetic=true 和 DENY_ALL。外部 dataset/evidence digest 不被视为来源 owner 认证。
6. estimate digest 有 state/action、组样本数、atom 数、每 atom 的 outcome/count/Q32 和逐成员源身份。
   原子 count 给出成员条数，StableId 使用既有 push_id framing；模型另绑定 dataset/model 身份与有序估计摘要。
7. controlled fit 在样本、组及最终返回前检查同一 WorkControl。completed 是累计工作单位，不是每次检查再扣一次。
   可读 code 证明有取消/deadline/操作数拒绝；没有把这个静态结论称为运行耗时或硬实时保证。

## 解析测试范围

两行 (r,next) 的同向/交叉配对保持 mean r=0、next 边缘各半，但给冻结 C(next)=±1/2 后，
前者 X=r+C 为 ±1，后者 X=0。固定 eta>0 时 CE 分别 −log(cosh eta)/eta 与 0。
这是联合配对确实能区分的两环境；旧模型仅 mean_outcome 与 branches 统计字段相同。
不同配对仍进入旧 estimate/model digest 的输入，不能把它们说成相同摘要或相同原件。
三个等 count atom 的 Q32 分配 1431655766、1431655765、1431655765 正好相加为 2^32。
反序输入仍规范一致；改 source evidence 仍改变摘要。测试还覆盖按 action/state 分离、未知 pair、重复证据和支持上限。
最终窄增量让反序的 6 源样本经 controlled fit，在 max_operations=7（6 样本+1 组）时与普通拟合整对象相等。
此唯一 +6/−1 替换的逆文本 SHA 精确恢复原 330589a7；核心与 lib 未变。7 的累计预算位置已沿实际 checkpoint 核对。
以上都是已读测试与手工数学检查；本页没有执行这些 Rust 测试。

## 对当前 Python 参考求值器的接口边界

此增量没有 innovation、clock、reset 或 terminal 语义字段，也没有 solver；不能补造 W=0 或把 next_state 当已完成终端。
调用 entropic 需要外部冻结的 continuation/净费用/完成合同；调用 polyhedral 还需要真实 paired innovation。
当前 Python 参考域要求 binary64 概率的精确有理和为 1。它不能把 count/N（例如 1/3）随意转成 float 后仍称原精确经验 law。
Q32 字段可给另一明确声明的有限 law，但其与 count/N 的投影误差必须另记；本轮没有增加这个适配器或误差背书。
