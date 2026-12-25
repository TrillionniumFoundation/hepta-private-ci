# 独立最终 Q24 冷核验 V1

状态：静态冻结候选，尚未执行或产生候选。执行权限和实际科学成本由根单独管理。本包不调用或导入任何求解器、Reader、native，也不读取 V1/V2/E payload。

## 实际来源与历史状态

实际 moment V3 job 为 `1a2ac561410-d253-24be7`。它只调用一次真实 BVLS，返回 status=1、nit=11，但原数值门报告 `FAILED_NO_CANDIDATE`。原 run result 为 4127 bytes、SHA256 `d883427c94a76b957311c1bdbe87e43a82cd78228a8b01ae10ef7a925fd0dc4e`；完整 fit 为 1783000 bytes、SHA256 `d16dd8a3740f853ba22cd4be09806d60dfe386665b2833bfef439e5d1856c131`。

实际 raw return 在数值门之前已文件及父目录 fsync：8825 bytes、SHA256 `da1a2a74292610a118c82db125629bfe21e617602ac857df05088972b07b8686`。实际 solver input 为 502048 bytes、SHA256 `1c80d36faef4e492405a0835cd84d91e9cfde4c610933417c8e9644d32a4ee37`。全部准确原始路径与 terminal/log pins 收在 SOURCE_BINDINGS.json；它们来自实际读取，不从缺失原件重建。

原 V3 source manifest `6a5e333e…` 及其 11 成员仍完整核验。旧方法合同 METHOD_CONTRACT.json 保持 `ab574bd1…` 原字节。本包新增的 verification 身份是 `q24_diagonal_normal_bound_post_result_v1`，明确是在本次失败之后提出，不把新数值界倒填进旧报告。

## 实际执行内容

`q24_admission.py` 核对新 narrow GO、全部旧文件 pin、实际原 request/exit/witness/stdout/stderr、原一次求解账本、原 parent/profile/lease、原 T1 与诊断来源。旧 GO 仅作为历史来源，新核验必须有新 GO。

`q24_numeric.py` 从原 Fraction T1 重新计算相同 Schur 尺度，并核对原实际输入里的尺度与 parent/targets。它核对真正传给 solver 的 binary64 design/response、完整原 raw/fun/cost 与原 unchanged consistency 门。然后按原 RNE+box 规则得到唯一 q，在 q 上直接计算原精确目标的 gradient 和 box normal residual，形成 `sum(r_j²/(2D_j))`。阈值仍是 `2^-30`。完整推导在 DERIVATION.md。

原 `active_mask` 不作为修改 raw 或添加边界容差的授权。新的 q 不是另一轮拟合或新优化点；它是原 raw 的原量化规则结果。只有新精确界通过才写 `POST_RESULT_CANDIDATE.head.json`，仅替换 parent 中原允许的 value/local/bias 坐标。Q/K、其他 head 字段、原 profile 与 lease 不变。

`q24_io.py` 的普通 Python API 审计限制核验进程：禁止 subprocess、网络、ctypes/native loading 和 NumPy/SciPy/autograd imports；禁止 held-out payload open；只允许写全新输出根。没有 chmod/chown 或改旧目录 metadata。该机制不声称是 OS sandbox。

统一新 writer 的任何写入、flush/fsync、目录 fsync 或 receipt 记账失败都触发 BaseException 型 fatal，不进入常规数值失败恢复。因此一个尚未计入 artifacts 的半写文件不会随后被忽略后再写其他产物。

## 控制材料与命令

EXECUTION_INPUTS_TEMPLATE.json 包含实际旧来源，`source_manifest`、`verification_contract` 和 `output_directory` 留空。根在新的 preparation 中填写实际完整 pin；不可改旧 GO 或旧冻结包。

GO_TEMPLATE.json 的状态是 `TEMPLATE_NOT_GO`，不能执行。根审阅新 source、数值推导、固定预算后，才能建立新的 `GO`，同时绑定新 inputs/source/verification-contract 和原失败 result。

命令形式：

    /usr/bin/python3.14 -I -S -B <新source>/q24_entry.py
      --inputs <新preparation>/EXECUTION_INPUTS.json --inputs-sha256 <实际SHA>
      --go <新preparation>/ROOT_GO.json --go-sha256 <实际SHA>
      --manifest <新source>/SOURCE_MANIFEST.json --manifest-sha256 <实际SHA>

外层必须实际设置 wall=180s、CPU quota=100%、memory=2GiB，且无重试。内部设 CPU120s、AS2GiB、single output≤8MiB、artifact 总量≤31MiB。当前 H runner 没有 outer log hard cap；外层日志单列实际 seen/stored 字节与完整终态，不宣称 32MiB 全输出硬限。原 profile lease 必须覆盖新 180s，不能续期或改名。

内部 wall/CPU 从 stdlib 导入后计时，包含新 admission/数值核验/此前输出，排除启动和最终 result serialization/fsync/exit。根必须保留并核对新的实际 request/exit/witness、完整 stdout/stderr 和外层成本。缺失或截断日志不得算零或宣称全成本闭合。

## 输出和后续

`Q24_POST_RESULT_START.json` 绑定新来源、GO、预算及原失败；`FINAL_Q24_OPTIMALITY_BOUNDS.json` 保留精确分数和各坐标 normal 项；通过后才有 `POST_RESULT_CANDIDATE.head.json`；`ORIGINAL_READ_INVENTORY.json` 和 `Q24_POST_RESULT.json` 保存访问范围、成本窗口与真实结果。数值拒绝或接口异常保持新拒绝，fatal/timeout 交实际 outer terminal 留痕，不拼造成功报告。

即使新数值门通过，原 V3 仍是 FAILED_NO_CANDIDATE。新候选只属于本次 post-result 验证，不赋予 V2 评价、selection、next-use、E release、完整 StudyChain 或 product adoption 权限。后续 evaluator 必须显式接入这个新来源，不能把它伪装成旧 V3 成功候选。

准备期只做源码静态审阅、AST 与 hash 检查：没有 source imports、诊断执行、solver/Reader/native/held-out 调用或 Git ref 写入。
