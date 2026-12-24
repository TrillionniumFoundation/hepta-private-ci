# E96 固定输入与复现 driver（SOURCE ONLY）

本包是已发表四核 dcdbfe219e814d54764bbdeb46e783eecafddba5 的薄执行层。没有 import 新科学模块、解码真实 NPZ/gzip、计算新导数或运行资格例。四核原字节保持；真实资格、owner 装配及科学派发仍须根代理审核和授权。

## 1. 具体入口与原始目标

入口为 `e96_driver.execute(bindings, output, checkpoint)`，输出实例必须来自本包 `e96_io.Output`。输入仍是原 STEP600、三 seed、原512训练行、完整320叶。没有新 holdout，没有换输入分布，没有修改原五门或原 first-feasible 选择。这里只形成32个新增参考导数与保存旧最优 dual 的投影；没有 LP、candidate、真实 endpoint 或训练更新。

原 `JointLowCost` constructor、`model_identity`、`ReferenceLedger`、完整 tree/moment 图来自明确固定源。新 loader 沿原 `pinned_inputs.load_model` 的完整参数/缓冲区 STEP600 比对逻辑，只把文件读取换成有界已验 SHA 的内存 NPZ；它不更换模型公式或权重。全部21角色必须等于 COST 保存的 original_identity。64×32 image_refiner.2.weight 必须来自该同一实际对象，另记录 SHA；旧 c 相等不能代替 W 身份。

新代码只开启 image_refiner.2.bias64 和 image_refiner.0.bias32 的 requires_grad。同一次原图的每个 moment 直接请求两个有序块，三次 reverse，不拆为不同图。是否能重现旧64字值尚待实际运行；差一个字也失败，不静默替换旧 a/λ。

## 2. 逐行可核条件

每个 seed 先从固定旧 weak/COST/PROPOSAL 核同一旧三行、c、bias、λ、旧 primal/dual 同值，再加载原模型。每行在登记一次图预算后运行 reference_row，保留全部96梯度、3 moment、4组320叶数组和10×32 hidden。

Replay 强制旧 REFERENCE_VALUES 的同 ID、同 dtype/shape，并逐字核3 moment、192个旧梯度字、1280个叶字；比较使用 C-order bytes，因此 +0/-0 不被数值相等掩盖。旧 REFERENCE_TRACE 的 tag/input SHA、旧64 hex、15次调用的输入/输出 SHA与结构也全部相同。call[7] 必须是 image_refiner.2、输入[1,10,32]，新 hidden SHA必须等于原记录。SOURCE_ROWS 和10个旧 PROBABILITY_ANCHORS 与同 row ID/prefix 对齐。

新32根梯度仍按 -Σdm/(5Σm) 聚合，quality与negative pixel按均值。成本延拓仍是已明确的 saved dyadic anchored function；hidden来自原 reference batch，y/π/w来自原 row-wise saved anchors。h=±1按既有理论的常值边界处理，不称它是整数 q+ 的导数。完整配对误差仍未知。

## 3. 有界读取与展开

INPUT_PLAN.json 与已发表 core 原件逐字相同，SHA 7b2d807c1312a44137ff5e7fc9828c7f555915d4d091ab71c1d9e366e865b7e7。33个唯一输入文件，一遍26,296,177 B；完整初末两遍应为66次读取、52,592,354 B。ReadSet 逐实际 os.read 返回字节记账，cap64MiB、66次、单文件4MiB，普通canonical文件、O_NOFOLLOW、打开前后fstat与完整 SHA。失败读取也消耗一次机会，不重读失败输入来覆盖事实。

每个 gzip 保存流恰好512 SOURCE_ROWS、5120 anchors、512 REFERENCE_TRACE。逐行上限131072 B，next 的实际读取长度还受 cap−已返回数据字节约束；数据额度耗尽时拒绝，失败后禁止再次 next/finish。每seed数据字节 cap 仍为16MiB、8MiB、32MiB；9流合计168MiB（176,160,768 B）。finish 另预留每流最多1个 EOF 探针返回字节，attempt 与实际0/1 B分别记账，因此9流API总返回字节硬上界为176,160,777 B。多余探针字节必拒绝，不能算成合格数据；成功时全部探针返回0 B。缺行、多行、坏JSON、重复键或非有限常量均失败。这里记录的是 gzip API返回字节，不冒充 zlib 内部全部运算计量。ReadSet 的读入主错保留原 error_type/error；关闭尝试及其独立 close_failure 另记。fd 在关闭尝试前解除持有，不重试 close；嵌套 finally 始终记录实际 wall/CPU。

13个 NPZ 先查ZIP目录：唯一 .npy 平面成员、无加密、只stored/deflated、最多128成员，单文件声明展开量≤16MiB、全任务声明量≤64MiB；先读≤10000 B的NPY头，要求非object、有限维/尺寸、shape×itemsize与ZIP成员字节恰好相符，再 allow_pickle=False 从同一已验字节解码。每个实际数组形状/类型/字节数另记，未知实际展开量不记0。这是上限，不是已执行观测。

上述52,592,354 B只指 driver 33个数据原件的首末读取，不包含后继owner的源码/解释器/运行库身份读取；owner费用必须单列，不能借此总数隐藏其它I/O。

## 4. 工作、输出及恢复

一张图固定15次dense call，646432 forward MAC；1536图上限992,919,552 MAC。新 reverse API上限4608，旧上游4608另列；backward MAC未知，记录实际wall/CPU。四核完整 Fraction checks 1,135,929，dyadic operations67,875,840、inputs1,489,920；driver没有额外Fraction运算。Python整数计数、字节比较、哈希、NumPy、JSON/压缩工作另计时间，不伪装为免费或含在Fraction数内。

本包 e96_io 是原 bridge_io 的明确cap分支：算法保持，need改用本核；TOTAL184MiB为最终RESULT/owner文件预留8MiB，单文件64MiB、原文trace32MiB、NPZ数组16MiB、单JSON16MiB。完整新工作根仍须owner最终核≤192MiB，不清除失败输出、不覆盖写失败后换名重试。

科学入口相对执行起点1100s、最终化1160s，且每次都调用外层绝对deadline检查。外层候选仍1200s/2GiB/CPU100%。导入、owner和最终manifest的绝对时间必须在后继执行层单列并最后核验；本薄层不能声称已替代外层收尾。

行失败后只记录实际已返回字和最后call/算术计数；在输出预算与收尾期限允许时尝试保存partial数组，失败写入不重试，不补算后续行。finally恢复每个requires_grad flag，核.grad为空、全部模型字未改、linear observer原绑定。原CPU RNG状态也必须相同。输入首末SHA、加载数组首末identity和9流EOF全部通过才可整体passed。若收尾失败，已完成的数值原件保留，整体不能通过。

## 5. 尚未执行的资格与owner接线

有限资格另包冻结并由根单独运行，覆盖精确算术/派生位长/锚点极值、旧字段错配、字值重放、EOF/ZIP上限和partial状态。不得把静态审阅写为资格通过。

已只读原 run_once/collect_once/gate/contract/bootstrap/runtime/ownership。旧collector有专用S3 endpoint工作和文件集合合同，不能直接把E96塞进去。后继只复用明确的owner/runtime骨架，新 entry、E96 schema、保存结果检查和最终deadline/文件集合必须独立冻结；不修改原科学源或结果。此包允许全文审阅，不构成执行授权。
