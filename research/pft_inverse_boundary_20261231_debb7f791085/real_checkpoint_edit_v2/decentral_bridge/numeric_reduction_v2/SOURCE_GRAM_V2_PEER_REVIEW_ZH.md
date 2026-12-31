# Source Gram V2 独立静态复核

## 审阅结论

审阅对象是 source_gram.py（8822 bytes，SHA256 7157f2052604fa3fbe2a4be6941b3e59d5b55c23e20563769c8d2393ba3a5ef3）及其调用路径。**“已绑定原始数据 + 非负对角权重 + 精确重建全部 normal statistics”足以证明 augmented Gram PSD**。在已检查的实现中，没有发现仅凭一个自洽 wire hash 就接受伪造统计量、漏查 raw source 或重复加入 prior 的路径。

该结论来自独立代码与回执审查。本审阅没有重新执行 20 项检查、两父实际记录或任何模型；已有运行结果保留为 root 的原回执，不被称为审阅者新跑的实验。

## 为什么可以去掉这段 Schur 消元

对每条原始行 aᵢ、目标 rᵢ 和权重 wᵢ≥0，精确重建

    G = Σᵢ wᵢ aᵢaᵢᵀ
    g = Σᵢ wᵢ aᵢrᵢ
    c = Σᵢ wᵢ rᵢ²

后，对任意 z,t 有

    [z;t]ᵀ [[G,g],[gᵀ,c]] [z;t]
      = Σᵢ wᵢ(aᵢᵀz+rᵢt)² ≥ 0.

用于 least-squares 能量时取 t=-1 即得到 zᵀGz-2gᵀz+c≥0。因此它同时覆盖 G 半正定、g 的 range 条件以及常数项不能伪造得过低的条件；不需要再次通过通用 Schur/RREF 重证同一性质。

这不是把任意声称为 Gram 的矩阵直接当作 PSD。_verify 先校验字段和源绑定，再用每个 Fraction 原始数逐项重建 G、g、c，并要求整个 DataNormalStat 与 expected 精确相等。任何一个源数据、矩阵、向量或常数被改动，仍会在绑定或精确等值门失败。

## 核查到的实际门

| 环节 | 具体实现与作用 |
|---|---|
| 类型与维数 | 精确 DataContext/DataNormalStat 类型；tuple/Fraction；行和列都受原 MAX_DIM=32 限制；sample_count 必须是 int，布尔值不能混入。 |
| 原始数据 | A、r、weights 全部验证；每个权重检查非负；保留原 RAW_SCHEMA，将完整对角 Ω 编入原始 source digest，没有局部重新归一化。 |
| 上下文与轴 | validate_context 验证 shared bindings、轴、分片 roster、非重叠 id 与 prior；stat 的 context/axis/raw digest 必须等于该上下文。 |
| wire | 沿用原 bounded canonical JSON 解析器，重复键、非 canonical 拼写、额外字段、错误 schema/axis、过大 Fraction 或错误预期 digest 均被拒绝。 |
| 精确源重算 | 原 Fraction 加乘都经 Work；先 raw_digest 匹配，再逐项重建并比较完整统计量，不仅比较一个哈希。 |
| 聚合 | contributions 必须完整、不重复、无外来 tag；raw_blocks 按上下文 roster 配齐，逐块重新验证；M、Mz0、z0ᵀMz0 对应的公共 prior 仅加入一次。 |
| 输出族 | 返回新的 SourceGramAggregate；不是旧 V1 solution 类型，未提供隐式 solver 或模型接受。 |
| 原限制 | MAX_BITS=4096、MAX_DIM=32、MAX_PARTS=16 及算术/消息/验证/哈希预算未改；V1 通用验证器未被改写。 |

API 接收的 context 仍需调用者独立准入。低层 source verifier 本身不证明父模型、B、H、K 的物理来源关系，也不把 worker 身份或外部数据因果关系变成已验证事实；模块 docstring 与原 attachment 的范围声明对此是一致的。

## 一个具体的工件读取一致性问题

已执行 checker 的历史版本为 check_actual_records.py，8480 bytes，SHA256 c4325d7097326bbc988d6dd9cdeba302cf53e288d537dad59edce018a9d913f4。

它先将六份文件读入 raw 并校验 bytes/SHA；但解析 projected_raw.private.npz 时又执行 np.load(npz_path)，而不是解析刚才已校验的 raw['projected_raw.private.npz']。这留下了“已校验工件字节”和“实际解码字节”不是同一次读取的缺口。

建议在后继、单独冻结的 checker 版本使用 BytesIO(raw['projected_raw.private.npz'])。保持原结果、原 manifest 与原 checker 的身份关系，不把旧运行重新标为修改后源码执行。

该缺口**没有形成已发现的错误数值接受**：此 checker 后续会将解码值重新生成精确 raw digest，与已钉住的 canonical context 比较，改动数值仍会被拒绝。但工件级 byte identity 与所消费文件之间不应依赖第二次路径读取；修复可使读取证据直接闭合。

## 已有真实证据与解释限制

审阅读取的 ACTUAL_RECORD_RESULTS.json 报告两父各一份 28×32 原始投影块均通过 V2 decode/source verification、原 stat 逐字节 encode 和单块 aggregate；同一次比较里旧 V1 仍因 4096-bit cap 拒绝。这些是 root 已执行回执，本审阅未重复执行。

| 指标 | configured_parent | latest_retained |
|---|---:|---:|
| V1 最大尝试分母位数 | 4122 | 4136 |
| V2 最大尝试分母位数 | 184 | 188 |
| V2 最大尝试分子位数 | 160 | 164 |

原结果总 wall 为 3.1737790080005652 s、CPU 为 2.8037490629999997 s，0 模型。20 项已有正/负检查覆盖非 PSD 伪造 normal、g/c 篡改、负权、原始输入改变、外来 context、缺失/重复分片、wire 伪造、超 4096-bit 输入与超限中间值；本审阅只核对该报告和代码，没有重新运行这些案例。

当前两份实际 context 的 prior 为零。validate_context 仍调用通用 psd(prior_metric)，所以对一般、非零且非平凡的精确 prior metric，原 Schur 位数预算仍可能构成后续阻塞。数据统计量的 source-Gram 路线并未自动为任意 prior 提供新的来源证明。

## 与数值重投影修复的关系

这两份实际 Typed 记录的 context/basis 身份属于旧 reduction；它们证明的是“这些固定存储值的 exact statistics 验证与聚合”，不证明旧 basis 在物理参数空间足够保护 K。

独立 numeric_reduction_v2 已在相同 H/K/r/weights/prior 上修复保护基泄漏，但它没有生成新 Typed block。两项结果不能合并表述成同一条“修复后的基→Typed→全 q224 求解→模型接受”的完整执行。

仍未覆盖：新基相应的 Typed 记录、q224 完整多块求解、840 记录、非零真实 prior 的来源证明与预算、物理网络工作者、F32 实际模型接受、独立 heldout。上述边界不否定当前的 exact Gram 验证结论。
