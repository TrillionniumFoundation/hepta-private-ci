# F32 Cell 适配器的有限测试计划（未执行）

## 当前状态与准入范围

本包有九个 `#[test]` 函数，原生 Rust 源尚未编译、AST 检查或执行。测试只覆盖隔离 adapter；没有真实 owner / gate / model / full-head 数值实现。预期由独立字面 bytes 和控制顺序给出，不由待测模块先运行生成。

测试入口 `tests/f32_vocab_boundary.rs` 只通过 path 引入新模块，不修改 lib.rs。若 Root 后续准入，按仓库 AGENTS 使用限定的 `just test -p codex-hepta-neuron --test f32_vocab_boundary -- --test-threads=1` 路径；具体 just 参数、编译器、Bazel/CI 分支须由真实构建入口核对。不得在本包上填写尚未发生的构建/测试成功。单线程避免九份完整 head fixture 并发占内存。构建与测试费用分开保留，不在此预报 wall。

## 九组有区分力的控制

| 组 | 实际经过的代码 | 独立预期 |
|---|---|---|
| 1 absolute patch | 完整 head 构造、三行覆盖、不可变 getters | 仅 0/2502/4797 行分别为字面 1/2/3 的 bits；全部其他行与 parent 零 bytes 一致；重复读取不累加 |
| 2 输入/末端几何 | 原长度、完整 hash、最后中心映射、最后 radius cap | 分别拒绝缺一字节、未重绑定 patch mutation、重绑后末端中心不符、重绑后 R=2^55+1；不能只靠 SHA 拒绝所有几何负例 |
| 3 route0 | 全流水和完整 50304 logits | selected head 为 parent；包括中部 −0 和末尾字面 1 的 201216 B 全输出逐字相同；body/gate/head 各 1/1/1 |
| 4 route1/重复 | 绝对 composed head 选择、owner duplicate 拒绝 | 首次只一次 body/gate/full-head；重复相同 request 没有第二次调用，无再次 patch add |
| 5 invalid/failure codes | finite 257 的 query 越域、code2/3/4/12 | code2 按合同 parent+诊断；3/4/12 拒绝且 head=0；不把 indexed 值当 bool |
| 6 返回后拒绝 | wrong evidence、typed Indeterminate、短 logits、Inf logits | 原返回 payload/错误保留；returned 正确、validated 不伪填；finish 仍被调用一次 |
| 7 live fence | 前置 fence、head 后 fence | 前者 0 compute，后者保留完整原 logits 但 accepted=false；二者不自动重发 |
| 8 finish unknown | 原完整 compute 后持久写 Indeterminate | 原 logits/output digest 保留，accepted=false，重复请求不能再派发 |
| 9 request 输入事实 | bundle/token bound/deadline/input_evidence | 全部在 owner.admit 前拒绝，无 compute |

fixture 只是完整形状的有限零父头与独立字面 patch。route/failure 的 mock 返回不证明 gate 算术；其固定 lease/evidence 不证明生产权限。内存 duplicate set 不是耐久 journal，不允许把本测试通过宣称真实 CAS、跨进程 exactly-once 或 native 正确性。

## 预计额外真实接口验收（本次不执行）

只有接上真实 owner/backend 后，才有意义单独核：
1. 认证完整实际 artifact/execution tuple，原 admission 写入后 dispatch；进程中断后只读原 operation，不二次执行。
2. 发布与 infer 并发时，held guard 或等价 CAS fence 保证完成前使用同一 generation/parent/patch；错误最后使用 lease 不可 accepted。
3. stable read buffers 真正活到 native 完成，输出容量在分配/接收前实施；解析、超时、pipe/write 失败保留 raw 和未知费用。
4. boolean HIA gate 的 ABI 状态与 Core 返回码分别检查；50304 native head 不经过现有 Q24 或小头接口。
5. 真实 parent/patch full-head 的结果只依据同一已核 native contract 与原 raw bytes 接受；合成测试不能证明 Torch 求和误差、质量或性能。

这些步骤没有在本包派发，不要求重跑任何旧 112/152/88 前向、旧 HIA qualifier 或模型科学实验。真实输入和调用预算由 Root 在新的具体来源/接口齐备后另行冻结。
