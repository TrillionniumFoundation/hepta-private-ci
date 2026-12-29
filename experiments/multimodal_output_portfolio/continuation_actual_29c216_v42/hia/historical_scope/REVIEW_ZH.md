# hia_backend_scope：已结束的 Q13 资格与仍缺的训练/推理接线

## 结论

原44项中的 `hia_backend_scope` 不应继续写成“sum/affine首00/20已完成、余批仍running/recovery”。已发表的R7原件证明：选定24批的官方结果已经由一次完整saved-only reader读回成功，21201 checks、4512 candidate words、4512 baseline words、各3760条真实组合边，其中各792条跨batch。它不再是运行中任务。

该事实只关闭固定Q13算子的选定官方actual闭包。原exit所要求的 typed numeric semantics、direct native forward/VJP、full-state ABI、同一scientific workload上的真实selected-runtime producer，仍没有整体闭合。不能把上述状态修正写成全F64或整个HeptaNeuron已原生。

本轮已在独立包 `runtime_hia_q13_text_affine_vjp_v1` 落下新的可审源码：完整4×94×16文本residual的两个buffer Core与实际H2文本支路适配。它是新定点数值profile，尚未调用官方Core/SMT/native，也未进入冻结NDU生产者。源码交付不是性能、科学或质量PASS。

## 1. 已恢复的历史实际证据

原件来源为 hepta-private-ci 已发表tree `145bcf0a390971609e2ee27dae4fe0e0dacdc670` 的 `q13_official_saved_reader_29c216_v3r7`。本轮按Git blob原字恢复并核SHA1/SHA256；本地路径、完整原工具响应和长度在 `RESTORATION.json`、`ACQUISITION*.original.json`。以下数字不是新运行结果。

| 原件 | 关键原字结论 |
|---|---|
| r7/RESULT.json，1296 B，306ae873d6bf20df226cec9777b3e6ee91322deba04f3830cdb429e29dfcd992 | checks21201；24批；candidate/baseline各4512词、3760边、792跨批；error=null；preservation_errors=[]；19.583434031999786s |
| r7/RECEIPT.original.json，768 B，79d8f6caf89f5658ed4be57d6923e9b0de56111eb5ed0d853851a8502a30f927 | passed=true；完整历史archive238069646 B、25708成员、SHA bf78e08ffc77e943df650eec806a784947647f04aabd17ed9c29926c73da272b |
| r7/NORMAL_COMPLETION.original.json，415 B，e5e03dfa1052470e35950accca30b628ca250d3d17690ee08ff81a590953e573 | 原local exec退出0；完整stdout绑定同archive与21201checks；它不是H job，不捏造H normal |
| r7/SOURCE.original.zip，50104 B，9e9b605099e1934d9671404a20834f9db5ea70666e8b47e1d5ed69a5400a60e9 | 14成员逐CRC/EOF，13源码/合同成员逐SHA；MF2581a4b8530081f285880b0f08cb27ac0dd41589e6930541bfdf9fd8ef3e71ce |

**本轮未重新取得/读回238MB完整历史archive。** 它的旧 `/dev/shm` 路径已不存在；本轮保留的是已发表小原件、输入身份表与准确reader源码。不能把旧receipt中的 `all_members_SHA_CRC_EOF=true`改写成本轮再次完成96正文和全部实际词的证明。

原报告还明确保留：92项paged originals、4项Git complete originals；`all_artifact_historical_pages_reaudited=false`；56 recovered semantic arguments、112 saved original arguments；24历史原件与6观察不可用原件；`lost_original_wire_bytes_reconstructed=false`。这些限制不能在账本中删掉。root当年的新00/12资格与旧失败/UNKNOWN分开，R7没有伪造缺失wire。

本轮全文静读 `official_measurements.py`、`role_join.py`、`q13_chain.py`：actual来自官方 `measurements.observations[*].candidate_native.values` 和 baseline同字段；expect仅用于对照。读取器使用 class-major g=6c+s，sum ordinal=5c+s，跨24批按MAP join，不再假定g//188。5条边/类都比较实际producer return与真实consumer argument，故792条跨批边没有被漏到各批expect内。native build/Core/proof/evaluation/context/workload/完整normal和60秒原profile边界仍在。

R7实际是同native的self-baseline，outcome unchanged，无adoption/收益声明。两侧词相等不能证明优化加速。sum V3/affine V3 的旧UNKNOWN及后来表示对齐获得的proved均属于各自版本；既有成功不追认早期失败。

## 2. 三种“native”必须分开

| 路径 | 已读真实能力 | 未覆盖 |
|---|---|---|
| Q13 sum/affine scalar-call | 原u64/bool、helper calls、输入域与输出word；同官方profile的机器证明及24批actual完整选定闭包 | 浮点算术、buffer loops、VJP、400-state、生成器及端到端训练 |
| 固定main0b508 HIA Q24 phase | 真正direct HIA borrowed-buffer x/v/b step；表查找、32次隐式二分、recovery与8输出在native ELF；早期有限actual保存 | 与F64 phase完全相同、该buffer profile的all-input refinement、全NDU/fullmodel、反向 |
| 58b6当前NDU | 真正独立Rust finite-law LINEARIZE/VJP与完整原wire；host生成/CE/driver/大部反向 | Rust不是HIA；scalar-call proof不自动批准该进程；没有HIA全F64/400-state ABI |

第二行来自固定main `0b508458f7fa0d5b6ac3345eae5100e21929410f`，不是声称已读最新main全仓。第三行是实际caller当前固定58b6，不是借文件名猜实现。

## 3. 真实服务与算子源给出的接入边界

本轮补取的固定Hepta `e8e4620c38ddad64a57a8fc54aed027fb85b82b7` API源有完整Git blob/SHA保全。`hia_agent_service.py` 的实际 public consumer是 acquire_slot/invoke_lease/release_slot；`hia_agent_buffers.py` 的 workload.v2传的是原字bytes快照，不是本地指针、别名或路径。native child建立独立分配；`hia_native_byte_abi.py` 的正式wrapper核extent/null/address wrap/可写别名。

该borrowed-byte profile允许已经验证的Core loops和内部calls，但明确不据此给termination/native quota定理；provider的资源与profile选择必须实际授权。现有成功scalar-call whitelist反而明确排除signed、float、buffer与loop。新增文本kernel不能借它的proof混入。

原闭合opcode表与native `_TYPES`当前只含integer/bool/unit/resources，没有F64算术类型。字节buffer能够保存F64位样式，不会把整数乘法变成IEEE乘法。下一F64步骤应明确扩充typed/operator/lowering/ABI语义及资格，而不是通过新profile名字声称已有。

## 4. 当前真实调用方还有哪些host部分

本轮按58b6的完整SOURCE_MANIFEST核17个选定文件原字，见 `CURRENT_PIPELINE*RESTORATION.json`；详细阅读范围见 `READ_SCOPE.json`。

- `gc_forward` 对真实两dev输入构建四模态/两sign候选，QVI的16tick、raw persistence/flow、实际actuator都在Python/NumPy。输入是已保存unit-F32提升值；当前另有新F/R实际链，但这不等同HIA encoder。
- `modal_native_adapter` 原raw weights及increment→Rust weighted moment/retained factor；psi/rho/kappa/A、tanh² risk、cubic隐式root、denominator、当前费外扣仍在host。
- `gc_objective` 与 `gc_cells` 执行action/context CE、raw log与normalization的完整两路；硬终点是固定条件下的导数，不是codec/argmax梯度。
- `gc_reverse` 合并五列、kernel-probability/critic、native C0 VJP、physical child carry、generator和readout/input/initial；400-state并未由一个现成HIA调用返回。
- 原 `text_block.pullback_affine` 返回1×16 additional_features和6392参数bar。它只是一个可移植的切口，不是全400state。

新源码针对最后这一切口保留实际source/owner/packet/state绑定，构造两完整native buffer程序。原head只加一次；反向必须显式选择分开原feature与量化feature的bar，或冻结本点量化偏移的局部surrogate模式后才同seed合并。默认有理seed门、显式量化误差与F64 materialization误差都保留。调用已有HIA lease，而不是假 `native_executor` callback或本地ctypes替代。

## 5. 最短实质落地顺序

第一项可审改动已经实现：一个明示新定点文本profile的整块forward/VJP source。它需要正式buffer profile选择、Core/build/native资格及完整returned-buffer actual后才能选择为新actuator。源码保持旧validator对新tape拒绝，未修改58b6或旧三臂；这避免让局部算子成功偷偷成为整个生产者成功。

第二项真正F64优先：严格复用已存在的6F64输入、13F64 LINEARIZE输出，以及同原tape+2seed→8F64 VJP。单独同点factor/所有诊断/异常/归一化链必须保留。详细函数签名、参数域、state生命周期、实数校核公式和最小opcode/文件接线见新包 `F64_NATIVE_NEXT_ZH.md`。这比直接声称“移植全图”更小且能与原actual逐字对照。

第三项才是明确的400-state运行时：boundary8/active320/age64/escape8、完整F64 layout与owner/epoch/source、forward tape与全state reverse；原HeptaNeuron固定main的Q24 cell representation宽度1..256，不能静默装入400F64。shared encoder/feature binding的Arc复用和最终authority/lease/revoke核仍需保留，shape适配不能凭空制造实际producer选择。

没有新的自然质量PASS，没有性能改善结论；未以工具数量、AST或代码op数量代替全模型资格。此次所有H/native/Core/SMT/model/science调用数均0；只有Git只读原字取得、源代码编写与静态元数据检查。
