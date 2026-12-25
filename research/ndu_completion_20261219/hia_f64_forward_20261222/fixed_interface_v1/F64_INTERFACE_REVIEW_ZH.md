# HIA 实际 F64 前向接口：固定源窄审

## 结论

当前已固定的 repaired HIA 闭包没有 F64 加法、乘法或 F64 标量 ABI。它已有真正的有界字节读写和 v9 的有界 u64 字读写。因此，原 21 角色模型快照可以原样作为受界输入，但现有字事务程序不能直接升级成浮点前向计算。第一项实质缺口是算术实现及其准入，不是再改 192 次事务的控制流程。

这不是“机器不支持浮点”的结论：固定 Final Native V3 的 Rust entropic backup 确实执行 f64 加、乘、exp/log；它的公开输入是经验联合律和 continuation map，未提供神经网络权重/输入数组的前向 ABI。两条接口不能混称。

本次仅阅读既有文件和已保存实际证据；0 新 H、0 import、0 Core/Native/SMT/模型、0 安装、0 Git 修改。完整字节来源见 F64_SOURCE_BINDINGS.json。没有重扫 4453 源树或重跑原事务。

## 1. 精确的缺失点

固定父提交为 Hepta 17a779bd834e64f50acdef296e2813e9d23daea1，实际 repaired 根：
/home/qian-qi/.cache/ndu-hia-evaluate-abi-output-repair-282018167c22-v3/isolated_checkout_v1

- hepta/hia_opcodes.py 的 WIDTHS/SCALARS/TYPES（16–26 行）只含 i/u8/16/32/64、isize/usize、bool/unit 和字节资源。_table（151–208 行）登记 int.add/mul.checked/wrap，没有浮点运算。
- hepta/hia_program.py::_type（78–81 行）对类型全集之外的 f64 明确 E_HIA_TYPE；hia_opcodes.opcode_spec（217–225 行）拒绝不存在的运算。不能仅在 JSON 中填一个新名字。
- hepta/hia_program_native.py 的 WIDTHS/_TYPES/SUPPORTED_OPCODES（46–62 行）与上述一致。operation 的加乘采用整数指令和整数溢出规则。
- hepta/hia_program_llvm.py::_llvm_type（169–180 行）只映射整数、bool/unit、buffer/chain；LLVM 本身具备 double 并不表示这个封闭 lowerer 接受它。
- hepta/hia_agent_runner.py::_CTYPES（31–34 行）只登记整数和 bool；hia_agent_buffers.validate_arguments（80–95 行）仍调用严格 scalar_value_valid。给 u64 传 Python float 会被拒绝，传 F64 的 u64 位表示只传输了位。
- hia_agent_binary64_native.py::bits/convert 是十进制 JSON 数值到 IEEE 位的转换；hia_agent_binary64_format_native.py::render_bits/render 是反向格式化。对应固定文档明确其整数算法和字节桥性质，两者不是 add/mul。

已完成的 ndu_f64_word_proposal_v1 仍为三个 u64 入参、一个 u64 返回。它证明有限位表示的条件提案与模型副本提交/恢复，没有执行浮点运算。

## 2. 有界数组通路已经存在

| 层 | 实际接口 | 已有范围 |
| --- | --- | --- |
| Core v1+ | buffer.load / buffer.store、readbuf / mutbuf | 单字节、usize 下标、权限及边界检查 |
| Core v9 | buffer.load.u64.le/be、buffer.store.u64.le/be | 显式字节序、允许未对齐、完整 8 字节先检查后访问 |
| VM | hia_program_runtime._Machine.operation 的 WORD_LOADS/WORD_STORES 分支（336–349 行） | index > extent 或 8 > extent-index 时先 trap；失败 store 不写前缀 |
| x86-64 | hia_program_native 的 WORD_MEMORY 分支（453–469 行） | 全宽无符号下标检查后才形成地址并读/写一个字 |
| 外部 ABI | hia_native_byte_abi._reference_normalize_exports / _reference_emit_wrapper | 1–8 个借用区、每区显式最大长度不超过 1 MiB、返回一个 u32；指针/长度展开、空区/地址溢出/含可写区的重叠检查 |
| Agent | workload.v2 + foreign_buffer_exports；hia_agent_buffers.export_manifest / validate_cases | 冻结函数及 extent；单 workload 全部外部快照至多 32 MiB |
| 实际消费 | HIAAgentService.invoke_lease（3530–3585 行） | 先冻结/检查 arguments，再原 runner；capture_buffers=True，返回实际完整缓冲区 artifact 和 process_output |

外部调用者传 bytes_hex 或 byte_length/fill_byte 快照，不传地址。原 runner 在隔离子进程创建实际内存。数值地址检查本身不证明任意指针来源或存活期；这里由既有 runner 的分配和同步调用负责。该 ABI 不提供跨调用共享可写模型内存，也不替代 SnapshotOwner 的版本/恢复协议。

单独的 hia_native_byte_runner.invoke_byte_program（76 行起）也是已存在的真实 Core→build→有限调用入口，编译成本与调用成本分别记录。本次未调用它；无需再造一个 runner 才能测试将来的有限算子。

## 3. 不能忽略的证明门

repaired service 的 native lowering_refinement 路径在 2829–2830 行直接将 nonempty foreign_buffer_exports 判为 unsupported，说明当前 Agent 独立 supplied-ELF machine refinement 只接受 scalar shared entry。固定 HIA_AGENT_BUFFER_LIFECYCLE.md 的 Proof boundary 与源码一致。

_required_claims（2999–3035 行）仍要求 objective 中每一项有精确 proved receipt。因此沿用原事务要求的 lowering_refinement 时，缓冲区入口不能靠有限正确结果或旧 u64 receipt 通过。新的有限算子实验须准确声明可获得的证据；如仍要求现有机器精化主门，则该证明支持也是明确缺口。不得修改旧 objective 或把 unsupported 写成 proved。

当前只证明普通 repaired 路径存在借用缓冲区调用合同；没有声称 live x230 已选中这个 profile，或旧 scalar lease 可以换 ABI。新函数/字节 ABI 要正常冻结新 context 和实际 receipt，旧 slot 不变。

## 4. 原 21 角色的最小真实算子落点

实际基线模型副本为 119864 B，SHA256：
116d4a470398ca3fe540b04e837f7ca1aa7d4a4d4f61c955bcc0424e8e85aaf8
完整布局见原 run_v1/transaction/MODEL_MAPPING.json（9909 B，6c7fce180cf8882240a3eba11eb171c2335a28e8d641408120cbcd71d32f615b）。

最小完整层可选 JointLowCost.linear("encoder.0", x)，仅计算 128→32 的仿射输出，尚不做 tanh：
- parameter::theta.encoder__0__bias：[6424,6680)，32 个 F64，256 B。
- parameter::theta.encoder__0__weight：[6680,39448)，[32,128]，32768 B。
- 输入必须来自另行固定的真实模型输入行，128 个 F64 / 1024 B；本次未读/选择/构造该行。
- 输出为 32 个 F64 / 256 B；注册 Linear 计费为 4096 MAC，偏置加法、解释器/位算法/进程和校验成本另列。
- 模型快照、输入和输出可用三个既有借用缓冲区表达；权重/输入只读，输出独占可写。整个 119864 B 模型小于既有 1 MiB extent 上限，21 角色及其余模型字节可以继续逐字核对。

准确模型源码为原 model.py（9383 B，a03e34fd752d09268cf530a80f60b82b0b8708f0c124023fa389468254cd8891）：linear 在65–67行调用 torch F.linear；draft 在86–95行随后使用 tanh、softmax、sigmoid。一个仿射层通过不等于这些非线性、完整策略、q+ 历史律或质量通过。

后续必须事前固定乘法/求和/偏置加入顺序、RN-even、±0/次正规、溢出及非有限拒绝、是否允许 FMA。即使数学表达式相同，也不能先声称与原 F.linear 位级相等。注册 4096 MAC 不能冒充位模拟的实际机器指令数或硬件加速收益。

## 5. 最小可复用路径与剩余工作

可直接复用：现有受界 byte ABI、Core v9 字 load/store、repaired runner 的完整输出保留、原真实模型快照/21 角色映射、已有 owner 的不可变输入和完整恢复，不改 Final Native V3，不重做事务。

缺失的真实部件：固定来源的 F64 add/mul 算术代码及其与所选 Core/Native 路径的正常绑定。保持现有 opcode 集合时，可另行研究用已存在整数/位操作写软件 binary64 程序；这属于新算术实现与新证据，本次未实现或声称已有。若选择直接硬件浮点 lowering，则需要显式扩展类型/解释器/编译器/ABI/证明，范围显然更大，不能伪装成一个 host adapter。

Final Native V3 的 joint_entropic.rs（12524 B，b5e030c0…8507e）在 evaluate 中真实执行 reward+continuation、eta 乘法、exp/exp_m1 和 log；FrozenJointEntropicTargetV1::new/continuation_value 接受并冻结有限 f64 字。其 JointEntropicEstimateV1 明确保留 numerical_error_bound=None、population_error_bound=None、DENY_ALL。joint_portfolio.rs 头部和 API 也明确不派发 backend。这条 Rust 接口可继续消费真实 continuation，但没有给当前权重执行 affine 的现成模型入口，不应改名成 HIA 前向。

本次没有发现可直接连接、立即运行的 F64 模型算子。建议下一源码任务先解决一个固定 finite-F64 add/mul 内核，再接上述 encoder.0；它比继续优化位提案事务更接近真实前向目标。原 HIA96 成功和全部边界保持。

## 读取范围

完整读回并保存身份：18 份相关来源（含源码、文档及来源 manifest）；repaired service 复读指定原函数块并沿用已经实际绑定的完整 SHA。两次可选文件名搜索遇 SSH session refused，均未产生执行任务，也不用于断言整个仓库不存在软件浮点库。当前封闭 Core 的不支持结论由完整类型/操作表和 lowerer 分支直接得到。
