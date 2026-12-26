# 确认 64 世界：原始 AST 生产者资格

## 实际结论

唯一事件已完成，并通过冻结的数值输入资格与资源验收。64 个已曝光世界、28,811 个完整状态，E6/R3 各执行一次原始 NumpyPolicy AST，共 57,622 次完整 Actor。所有新输出先封存，再读取旧 checked 评价载荷。两个父策略的动作逐状态完全相同，故按预先冻结的规则复用全部旧价值与完整支付分布，未重跑 DP。

这是输入生产者资格，不是新权重或模型能力提升。2,881,100 个 F64 字中，E6 有 923,806 个不同，R3 有 923,450 个不同。不能继续把原有 305 世界缓存称为单一算序生产；后续比较应使用前 241 个原始 `@` 缓存和此次 64 个原始 `@` 缓存，同时披露它们来自不同执行事件。

## 冻结与执行顺序

协议 SHA 为 `e98e9725633dcc48dfc446f576c39adc52fdd7b82363fa11a210cf99ca6155f9`。唯一 H 作业 `1a29a95a2b9-d253-616b`，键 `wsp0b80-confirm64-original-ast-reviewed-once-v2`，最终 succeeded/exit 0，输出完整持久化，无重试、超时或取消。原始回执保存在 `SCIENTIFIC_COMPLETION_RECEIPT.json`。

E6 模型 SHA 为 `e6e85fcf88331ac130ac08ca2cd0afcf1482d8526abd6542664ee71360de7de4`；R3 为 `90bfccc4a25c7facf56fa960f6cd613ee994602a7ed7cc97b3e9ec8ea80b1aff`。世界仍为此前已曝光的 32 IID、32 OOD，没有新采样。21 项源码身份在归档时再次核验。

两个子进程预建并阻塞于各自 stdin 门；Actor 完成全部 forward50、actions、E6 X85 和 manifest/seal 后，控制器才释放比较阶段。Actor 读取旧参考评价载荷次数为零。比较阶段核验完整 seal、1,282 项旧文件 SHA、实际用于旧评价的 128 个父动作文件，并分别从旧、新 Q 独立执行 first-legal 解码。

数值 profile 前后均为 `184e362b2f4514bbf97f27f2ca5b90d91ed812b68c5f2e65012201d5be8beba8`，包括 Python 3.14.4、NumPy 2.3.5、单线程 OpenBLAS。原始 AST 未改为 checked sum。历史未记录的运行时分派/浮点环境仍未知，`full_kernel_equivalence_proven=false`；不宣称所有可能输入上的跨实现等价。

## 实际计数

| 项目 | 结果 |
|---|---:|
| 世界 / 状态 | 64 / 28,811 |
| E6 / R3 完整 Actor | 28,811 / 28,811 |
| 保存 X85 的额外 public43 计算 | 28,811 行 |
| 旧、新 first-legal 解码 | 115,244 次 |
| E6 / R3 动作差异 | 0 / 0 |
| E6 / R3 F64 字差异 | 923,806 / 923,450 |
| 复用 / 重算世界 | 64 / 0 |
| 复用价值数组 / 完整 PMF | 512 / 256 |
| 新 legacy DP / canonical DP / PMF | 0 / 0 / 0 |
| 旧 PMF 合法性 / CVaR 核验 | 各 256 次 |
| 拟合 / 新参数 / teacher max-DP / 新世界 / adopt | 全部 0 |

复用要求同一完整状态、掩码、转移核、奖励和费用合同内，所有状态动作相同。若任一父策略任一动作改变，冻结代码会对该世界两个父模型、两 law 全部重新计算 legacy/canonical 价值与完整 PMF。本次没有触发该分支。

下游入口 `QUALIFIED_BASELINE_INPUTS.json`，279,381 字节，SHA `c36df4cd7fba99f157e0faf63656244c1c33806706b86ccb0c1f859d584cb74e`，逐世界绑定新原始 AST forward/actions、允许世界和已验证可复用的两 law 评价。不能脱离实际评价动作身份引用旧值。

## 资源与成本

post-artifact-fsync stdout 总 CPU **5.149528697 秒**、wall **5.361346725 秒**。Actor 子进程退出 CPU 3.227072 秒、比较 1.790374 秒；比较等待 Actor seal 的 3.445695523 秒已包含于总 wall，等待期间未科学计算。最终输出 **15,751,512 字节**，包含锁和 320 字节终末收据自身。收据 SHA `04248e5eb35e5a18bad45a6a98df0b47bc8d661b6cffaae5dc46289c350d7752`。早期结果时间、终末收据、fsync 后 stdout 和外层 H 持久化终态分别保存，不把较早快照当最终成本。

独立只读观察作业 `1a29a959ccd-d253-616a` 实际核实三进程在同一 cgroup，memory.max=2,147,483,648，cpu.max=100000 100000。子进程 CPU soft/hard 均 240/250 秒，控制器 30/32 秒，名义硬分区 532 秒，低于 600 秒预算。写前预扣输出分区共 240 MiB，低于 256 MiB。

Actor 自身峰值 RSS 44,152 KiB，比较 38,252 KiB，控制器 21,744 KiB。RUSAGE_CHILDREN 的 44,152 KiB 是累计已退出子进程峰值，不能当每阶段独立峰值；cgroup memory.current=36,073,472 字节只是观察快照。

观察器另耗 CPU 0.026563 秒、wall 1.103272016 秒；远端归档另耗 CPU 0.530139223 秒、wall 0.536086205 秒。接收端完整 SHA、CRC、成员核验另见 LOCAL_RAW_ARCHIVE_VERIFICATION.json。存储与通信成本没有被假定为零或已定价的 NDU 净收益；`production_NDU_qualified=false`。

## 完整证据与失败保留

原始包 `Hepta_Confirm64_Original_AST_Qualified_Raw_20261221_0b80.private.zip` 为 25,438,256 字节，SHA `4262c0f34fd9ea2ce5b86b2b6a3435e587e0ec6d63038713b7baa97c7610b7d0`。2,230 个成员包含全部科学输出、1,282 个旧引用对应的 983 个去重字节资产、完整执行前源码与允许输入。两端验证 CRC，接收端逐项校验全部 2,229 个 manifest 成员。分块传输只读错误与固定版本重读有记录，没有重跑科学事件。外层完成包补齐 H 回执、实时资源观察、独立审阅及本文；保存身份见 LIBRARY_RECEIPTS.json。

原 196-head v1 在首个 baseline 字身份门失败，尚未进入 teacher 转换、Gram 或拟合。失败原字与首 368 行诊断已保存在 [生产者诊断提交](https://github.com/TrillionniumFoundation/hepta-private-ci/tree/1d627c5608699c47abcf98444fddfbad75a2fd68/research/wsp_head196_producer_identity_20261221_0b80)：原始 `@` 逐字匹配，checked 实现有 362 行不同、动作仍相同。本次未覆盖这些记录。早期确认 64 的资源 v1 草案未执行；资源修订和独审均保留。

## 下一步的固定边界

196 v2 将固定 core/W1，只编辑 W2 的 4×48 和四个 bias。全部 305 世界使用原始 AST `@`，实际 48 项乘积加 bias 为残差中心；177 世界拟合，两个已经曝光的 64 世界只审计。直接球约束 QP 与 PGD 共享目标、Gram、正则和半径，七组参数全部封存后才评价两 law。旧 teacher 图与本次 Actor 数值资格分别注明来源。F64 精确张量封装、正式运行时编辑/恢复另属功能资格事件；不改生产模型，不把数值资格合成为质量接纳。完整 v2 源码及协议仍须审阅后执行。
