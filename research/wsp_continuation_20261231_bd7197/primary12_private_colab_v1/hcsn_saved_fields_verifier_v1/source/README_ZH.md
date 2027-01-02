# HCSN 两个保存字段：独立验收器 v1

当前交付为源码与未签准入模板；没有执行目标算术、RNE、搜索、模型、C.score、SDK、VM 或 native。Root 是唯一实际派发者。

## 输入和结论

读取原 r2 已保存的 HCSN_L1.f32le 与 HCSN_L2.f32le，分别 384 B。其 SHA 固定为 f49753b6379fe87a5ae2655ca6ca5fd80a63131e0cf3e16b6191b5ea8de0f65f 与 f441055f3a1f3bf830a7a154866ee25f9018bf8cb4a76780c4625040f5fd4571。其余 15 件输入构成原 domain、原 parent/current、历史独审、r2 局部结果与失败链。

原 r2 整体 FAILED_RUNTIME_AFTER_UNCHANGED 永久保留。本次新结果只可能是对这两个已保存字段的新独立验收，不会将原任务改为成功。

新验收逐字核前 48 字、完整中心对称与四字结构、原母锚，按原 379 行 exact 系数检查 anchor 与两字段；比较全部 1137 个保存 slack，其中候选 758 个来自原 PHYSICAL_CHECK。三对象各一次读出原 posterior linear L1 与原 QP ½aᵀHa；物理 posterior squared 是后者两倍。输出精确差，不据此重选字段，也不称新最优、质量或 NDU 改善。

完整解释、位宽和原 RMS 作用范围见 PROOF_AND_SCOPE_ZH.md；机器合同见 PROTOCOL.json。

## 原件与新源码

source/saved_custody.py 原字复用。domain_reader.py 的六个指定函数体原字复用旧 saved_decode，排除 fixed_targets 与 decode_inputs。arithmetic 的运算不变，只把输入/行计数上限收紧到 4964/1137。outer 的控制逻辑不变，只改新 execution_id 与 schema。worker 改为四个目标模块、新入口、fresh cp437 preload 与保存 after-runtime/diff 后再判断。verify_saved_fields 是新的 independent saved-only 算术，不调用原 payload_check 或 path_math。

history/r2 和 history/original_primary12_algebra.py 只用于可复核派生、原单位定义与历史，不加载执行。所有读取的实际数据仍是 INPUT_REQUIREMENTS 中固定的原件。

## 两阶段

1. Root 验证源码闭包和 peer review 后，以全新命名空间运行 metadata。metadata 读原输入 bytes/SHA，初始化受控 stdlib、验证 codec 与 loaded/runtime 映射；四个目标模块执行数为零，不解码字段。
2. Root 将真实 metadata result、outer 退出、source review 和实际 config 的 bytes/SHA 写入独立 admission；科学模板默认为 false。
3. 同一新目录仅一次 saved-only verification。仅 source PASS 或内部成功记录均不足以接受；后核、完整收尾、外部真实 exit0 和归档成功都必须成立。所有失败目录/原始日志必须保留，即使 ZIP 不完整。

各阶段 parent/child 合计 CPU40/42 秒、AS512 MiB、一个 CPU；work50秒、child alarm52秒、Root 正常外层 TERM55/KILL1。输出含原件、日志、STORE ZIP 与 receipt 合计3 MiB。没有提高旧预算。

使用 templates/ROOT_REQUESTS.template.json 构造实际参数。模板中的真实 timeout 路径、freeze/config hash、source review 和 metadata 绑定必须由 Root 填入；不能运行占位值。推荐将全包 create-only 物化到 dev/shm 的新目录以避免持久盘满；不可覆盖任何旧实际任务。

## 保管与诊断

新 preload 精确读取已观察的 cp437 源码身份。在 before baseline 前加载 cp437 和 UTF-8。after-runtime 与 diff 必须先写盘，再检查相等。受控失败只在原收尾窗口内额外尝试一次 capture；突发退出仍可能仅有 prefix。

原 after-runtime 缺件不补造。cp437 只是一项可复现的原 preload 遗漏；本包不宣称它就是旧失败的全部原因。原 tau=1 两条返回逐字保留，既不重新舍入，也不恢复未保存的全 slack。

完整 actual_once/metadata_once 和各 outer 目录含私有系数、输入路径和原观察，后续应进入私有 Library 原包。公开结果仅使用独立白名单投影，不直接推原 private 文件。源码本身没有嵌入私有字段或系数。
