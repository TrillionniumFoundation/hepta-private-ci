# 单更新的 held-out 原始输出保留增量 V2

状态：SOURCE_ONLY。0 新模型调用、0 H、0 Rust、0 普通 ref；该增量尚未执行。父单更新包为 9f02dd60f9094ba7c70928d5fb33f330191332c7（107977 B / 446277bf47f9b73f3230eb250e92f382d92b835578e5d46f5e15bf6931355775），原包不改。当前增量只改 training_evaluate.py 与 training_runner.py，37 个科学源中其余 35 件逐字不变；固定 gate、固定旧 auxiliary pair、candidate 六试探菜单及单次 context_ndu 更新不变。

## 1. 实际调用与新增保留

原 training_runner.run_arm 在更新前后各调用 validation/test 的 evaluate。原 evaluate 无论 phase 都真实调用 forward_dataset；仅 final 设置 retain_predictions=True 并写四个 FINAL.*.pt。initial 原来只留 law/误差摘要，没有初始重建原件。

本增量将这四次既有调用的 retain_predictions 都设为 True。forward_dataset 在相同的 16 个 B8 predict 调用后复制已取得的 output，不增加一次模型 forward。更新前新写四个 INITIAL.context_ndu.{image,speech}.{validation,test}.pt；最终四个 FINAL 文件的字段、顺序和计算来源保留。每件均含 reconstruction、per_example_mse、continuation、lengths、rows 和当次 Fence generation。初始与最终 generation 可以不同，不伪称同一个参数世代。

每个模态/划分另写一件 HELDOUT_INPUT.context_ndu.{image,speech}.{validation,test}.pt，合计四件，含完整 target、bool mask、lengths、rows、normalized_inputs 身份及初始 generation。图像 mask 全为 true；语音 mask 是 arange(4096) < valid length，与实际 terminal 的 valid-sample 支持一致。normalized_inputs 分别绑定 source、target、mask、lengths 的 dtype/device/shape/全 tensor 字节 SHA 及原 rows。原 14 文件的全字节身份仍由 unchanged training_data loader 接纳；新增 target 文件不替代原输入。

final evaluate 接收该 split 的 initial.private_inputs。它比较当前 normalized input 身份与初始记录，并比较原 Evidence.private_files 中的文件 pin。该检查是同一 owner 中的内存回执接合，不是对已写私有文件的第二次磁盘读取。最终外层归档/收取仍须全字节重验 private_files；本增量不扩大为抗恶意同 UID 修改证明。

## 2. 精确文件与资源界

初始单更新已有 CURRENT、GRADIENT_POINT、GRADIENT 及四个 FINAL 文件，至多七个不同私有名称。新增四个 INITIAL 和四个 HELDOUT_INPUT，完成路径至多十五件；原三十二件门不变。CURRENT 的原替换语义不改，不保留被覆盖的历史版本。

原单件 4 MiB、私有保留 64 MiB、公共单件 4 MiB/共享 32 MiB、科学 450 秒/整树 540 秒/外层 600 秒、1 CPU、Torch/interop 各 1、AS 16 GiB 全部不变。已有七件按原单件门保守计 28 MiB；新增八件最多 32 MiB，完成保留最多 60 MiB。加一次最多 4 MiB 的 .pending，保守目录字节界为 64 MiB。失败时不继续另一轮模型或替换菜单；失败前缀仍须收取。

新增逻辑 tensor 元素字节为 10625024：四个 INITIAL 合计 5002240，四个 target/mask/lengths 合计 5622784。此数字不包含 Torch archive headers/pickle 字段、字符串、storage aliasing 和序列化开销，不能当作文件大小证明。完整新增文件的运行时硬上界是 8 × 4 MiB；实际每件超限仍由 unchanged Evidence.tensors 拒绝，不能临时扩帽。

Evidence.tensors 先在 BytesIO 中 torch.save，再检查文件大小，这是原实现。故上述文件帽不是中间分配硬上界；原 AS/正常外层内存合同继续约束实际进程。新增 clone/hash/serialization/I/O 的时间和 physical evidence bytes 不视为免费；它们计入原总时限和取证写入量，但不是 Y 内的已校准费用。公共评价 JSON 增长也必须通过原共享 32 MiB 门。

## 3. 语义与失败边界

这仅提供已观察开发留出输入/输出的可复核原件，不证明泛化、自然多模态联合收益、实际净终值或已执行的 output portfolio 改善。后续同模态输出凸混合是另一项后处理；实际推理如使用两个重建，必须计两次 decoder 成本。本包不执行该后处理。

拒绝 phase/split 或缺 initial receipts 发生在对应 evaluate 的 forward 前；final 输入身份不一致在其既有 forward 后被发现，已发生工作继续由原 meter 记录，不能称零成本拒绝。任一 tensor/document 写入失败沿原 run_arm 异常与 Evidence retention 路线保留，completed 不被升级。原 Evidence.document 只有文件 fsync，没有父目录 fsync；返回不构成崩溃后公共目录项持久性或生产激活证明。原 CURRENT 的替换与私有目录屏障保持原字节，不能用此增量推断失败时磁盘已回滚旧 CURRENT。

## 4. 独立可核材料

before/after 保留两件完整源；EVALUATE.patch 和 RUNNER.patch 可分别正向重建，合计 46 additions + 16 deletions = 62 changed lines。SOURCE_FREEZE.json 精确列 37 件/237326 B，PARENT_SOURCE_FREEZE.json 保留已审单更新基线；SOURCE_PARENT_JOIN.json 区分两件变更与 35 件不变。INPUT14_CONTRACT.original.json 原字继承父包，未声称现存路径或 Torch 解释器已重新核验。

support/ 保留 unchanged forward_dataset、tensor identity/terminal、Evidence、原 input loader、入口、环境和原 gate/updates，用于核调用与资源。VERIFY_STATIC_ONLY.py 只作字节、差分重建和 AST 静态检查，不 import 候选/Torch、不执行模型或数学资格菜单。真正 stage/训练需另外固定物理 source root、输入 14 件、环境与完整 owner，并经 Root 准入。
