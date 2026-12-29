# 固定 Direct-after 文本候选的真实 static15 管线设计

状态：SOURCE-ONLY 最小设计，尚未形成完整可执行源码或提交实际请求。此次仅查看已保存源文件、清单与原结果；没有导入候选、执行模型、codec、score、native、FD，亦无 H/Git 调用。

## 1. 唯一候选与唯一比较

从原 Direct 实际 `NEW11_AFTER.npz` 恢复原 11 块，先核完整 NPZ、每块原始 `<f8` 字及原 after actuator/critic 身份。只用 reference V2 已保存的 `T_weight.f64le`（48,128 B）和 `T_bias.f64le`（3,008 B）替换 6,392 个文本词；不在新作业重新运行解析构造。原 old23、kernel、I/A/V 六块、modal_drive、critic 两块、beta、固定文本位置与原费用全部保持原字。

数据固定为原 P18_08、P31_06 两条已曝光 development 输入。仅生成每行 static mask 15 的完整四模态输出，共 2 bundles / 8 payloads。比较对象是已保存原 Direct-after static15 原件，不重新运行旧模型，也不搜索其它 mask。原 Direct-before、after、Joint、N7 均不修改。

原 critic 的 identity 含 actuator identity。新文本 owner 会改变 actuator identity，因此新合法 critic owner 须以原 115 个 critic 参数重新绑定；这只改变身份封口，参数字节不变，实际 critic forward/policy 调用仍为 0。旧 critic 对象及身份一并保存，不能把旧身份冒称新 owner 的合法 controller。

## 2. 真实调用路径

1. 按原 80 成员 parent manifest 和原 Direct 12 成员 manifest 核全部源字、Python/NumPy 环境与公开输入绑定。用原 `mm4_inputs.load_public`、`mm4_restore.load` 恢复同一两 packet、两组旧 embedding、old23 和 kernel。没有 foundation encoder forward。
2. 读取并完整保全原 Direct-after 11 块及两份 candidate F64 文件，再进行 shape / finite / box / SHA 检查。原 after owner 构造与新 text/actuator/critic 构造各自保留完整请求、返回和身份；九个非文本新块及 old23/kernel 全字比较。
3. 每行调用原 `modal_execution.prepare_root`，得到真实 input → initial400 → readout → 四 head；再原 `common_static` 按 T/I/A/V 顺序执行四 actuator。文本使用原 `vendor/text_block.py` 的 16 乘、15 次累加、bias、beta、原 head 顺序及严格 firstmax。
4. 新的极小 `fixed_static15_frame` 只把已产生的 `common.frame.output` 绑定成原 `Frame(kind='static_subset', action=15)`，调用原 `_frame` 和 `validate`；不调用 `static_subsets` 的 16 路枚举。其 state、composed tape、全部 output rows 和 history 均指向原真实 common 链。原 `direct_live.validate_common` 随后再次核该 frame 等于四步最终 output。
5. 每行原 `execution.emit` → `media.compose`，原 codec hooks 全部保全 serialize/decode/visible 检查返回。因为 mask15 frame 不触发 `emit` 内仅对 action1 的文本检查，新包装器显式再调用一次原 `text.verify_emitted`，输入是本行 common 第一步的原 `text_tape` 与真实 emitted 返回；它读取已返回的 decoder 值，不增加 decoder 调用。
6. 两行完整 typed generation 与全部 8 份 payload 文件须 durable 封口并逐字读回。只有新 `fixed-static15` seal 完整通过，才接已曝光 export 的只读准入和评分。
7. 原 `media.exact_reward` 各运行一次，保存完整四模态 quality、joint Fraction 和 decode/visible 返回。各行先在 Fraction 中减去原 `fees[i]['static_total'][15]`，再按原方式转 F64，以原 `original._context` 做一次两行均匀 context CE。
8. 同一冻结 `SmoothTerminal`（原 target alignment、labels、numeric targets、joint-min 条件不变）由原 `direct_live.forward` 对两行各计算一次，再一次原 smooth context CE。它会返回终端局部 output_gradient；完整保存，但不调用 pullback、不训练、不把它称硬 codec 梯度。

这是一条真实固定 static15 输出/费用/两行 CE 验证。没有任何 recursive C0/LINEARIZE/VJP 或 paid rollout，故不称完整递归 NDU 已重新通过。

## 3. 旧门不能冒用：新 8-payload export 准入

原 `mm4_direct.verify_closed` 强制 32 bundles / 128 payloads；原 `DirectTargetCache.reuse` 也明确依赖该旧门和两个完整 Direct endpoint。本次不放宽、不伪造它们。

新独立 `fixed_static15_targets.py` 继承原 `load_exports` 的全部字节、来源、readback、cohort、observation、原 target law、terminal、固定 positions/targets 验证，用新的 2-bundle / 8-payload seal 替换其调用侧接口。它不调用旧 cache 的私有 `_value`，不把 kind 伪装成 `direct`，不打开任何原私有目标源文件。三个依赖仍只允许原 Joint 成功只读导出的 `EXPOSED_TARGET_RETURN.json`、`FIXED_TERMINAL_DEFINITION.json`、readback `RESULT.json`，且按原固定 bytes/SHA 读入后先保全再解析。

这些目标已用于原训练和构造，新的生成先封口不恢复盲测性质。报告分别记本轮 3 次已曝光 export artifact 读取、0 次新私有 target-source 读取、历史 exposure，不声称整个研究没有读过目标。

## 4. 原始返回、判定和失败保全

每个 named operation 先保存完整请求/intent，再调用，完整返回或异常先保存后检查。模型/typed graph 使用原已实测的 MM4 encoder/registry 和 immutable NPY buffer 读回；只在新保存层补明确的目录同步 ACK 和最终全 graph/数组读回。不能仅依据 `durable:true` 自报或只读 scalar 摘要。

新返回中要保留两类不同结论：

- `execution_passed`：源/输入/owner/环境/预算/完整返回、全 typed/bytes、计数、close/归档均满足。
- `candidate_effect`：真实 8 个固定位置与 reference 对应、完整文本 hard score、全部四模态 joint、原费后 hard CE 和 smooth CE 的实际差。负收益也是完整结果，不以重试/换候选隐藏。

原 reference 的 8/8 只能作为预期；真实管线必须核新 root features、对应原 head 字与保存 reference 输入完全一致，再比较 8×94 原 scalar 输出字。全部 I/A/V hard payload SHA 必须等于原 Direct-after mask15；文本 visible 部分不变及 firstmax 由原门检查。八字符正确不自动等同全文文本 quality 为 1 或联合收益已提升。

失败时保存第一个已返回值、确切异常、requested/entered/returned/durably_retained 四种边界、未 ACK 范围、已有 payload、完整失败前缀；存储/close/归档失败不能记为成功。final success 必须同时满足科学状态、全字 readback、close 与真实 normal 成功。

## 5. 计数与资源提案

`CALL_PLAN.json` 给 81 个计划核心 named 调用（78 个原 Recorder/新 frame/门调用，加原 direct_live 的 3 个 retained 调用），以及单个两行 endpoint 的实际工作向量。它不是整个作业总调用数：输入/owner 恢复、文件准入、参数构造、fee、export 解析、retention/归档需在最终源码停改后分别冻结，不能把手算当实测。

主矩阵固定：2 root graphs、8 actuator forwards、2 hard bundles、8 payloads、2 hard rewards、2 frozen smooth terminals、2 context CE；0 encoder / paid ticks / actor / kernel forward / critic / native / VJP / FD / optimizer / mask search。

建议后续 ROG 原环境单次合同为 1 CPU/1 thread、AS 2 GiB、work 240 s、child CPU soft200/hard220 s、outer child wait300 s、normal360 s、raw evidence1 GiB、compressed evidence512 MiB、archive768 MiB、现场空闲3 GiB；最终须根按真实资源复核。上述是拒绝上限，不是完成时间或空间保证。旧 Direct 全研究保存 STATUS 为 wall107.65 s、CPU68.98+1.69 s、RSS256216 KiB，且包括6次双行生成/两张16-mask硬表和反向/FD；这仅支持本次较小矩阵的计划，不能当新环境性能保证。

输入为已曝光私有 development 数据，不适用仅公开数学输入的云 profile。ROG 路径/资源由根核验；若改云必须有独立允许这些输入与产物容量的合同，不能沿公开 CPU 数学 profile 偷带。

## 6. 最小实现分工与剩余边界

拟新增 `fixed_static15.py`（真实 endpoint/score）、`fixed_static15_targets.py`（新 seal + 原 export 严格验证）、`fixed_checkpoint.py`（after11 + saved T words 准入）、`fixed_retention.py`（原 typed 闭包的薄持久化/完整读回适配）、`run_once.py` 与 `execute_once.py`（有界普通作业）。已通过的数学/vendor 源逐字继承，旧 run/FD/proposal 不调用。

当前设计已确定输入身份和具体调用点，但尚未宣称完整运行器、源 MF、全作业确切调用数、normal 请求已冻结。下一源码阶段要闭合这四项，再交独立 peer 和根唯一实际启动。
