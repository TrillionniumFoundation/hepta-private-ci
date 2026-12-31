# 两父精确物理先验：四个有限批次准备

实际完成原B字节恢复、metadata/hash核对、四份数学合同及单批operator源码准备。新增Gram/source-check/SVD/模型/provider请求均0。prepared协议和未绑定bootstrap均拒绝执行；源码中的状态字段不能授予外部许可。

## 数学与来源

原两个768×224 F64 B逐字节复用，不再次SVD/QR或量化。原parent、graph、五数组、保护及reference problem身份完整保留。p=d=0、λ=1，本阶段形成存储B定义的精确M=BᵀB；g=c=0仍走完整source核验，不省略residual列。旧F64 reference_metric只是身份，不能代替精确M；数值B也不等于精确Null(K)。

每父物理行0..511与512..767分别16/8个32行partition。224坐标按16分组，14对角和91cross完整保留；primal宽16/32，augment宽17/33。Typed MAX_AXIS512 / MAX_PARTS16 / MAX_DIM32不变，坐标分组不代表物理参数独立。

| 单父批次 | source记录 | make+verify整数乘法 | 加法 | loop合计 |
|---|---:|---:|---:|---:|
| 512行 | 1680 | 57,788,416 | 54,469,632 | 112,258,048 |
| 256行 | 840 | 28,894,208 | 27,234,816 | 56,129,024 |
| 两父四批 | 5040 | 173,365,248 | 163,408,896 | 336,774,144 |

每32行、augment宽k，两次循环的乘法为64(k+k(k+1)/2)，加法为64k(k+1)/2。原核不会因N=1或residual=0省略这些操作。

再计row-majorant 322,560/161,280、pair merge 1,600,144/800,072、每批full768 transport guard 2,304，单批原Work总算术114,183,056/57,092,680，两父342,551,472。Typed操作5251/2731，Gram重构3360/1680（包含make与原源verify）。hash、validation、转换、codec、I/O和监督成本分别报告，200M算术门不代表全成本已通过。

## 正常资源与五项输入

原BatchBudget保持process CPU500秒、wall550秒、算术200M/hash1GiB/validation250M/逻辑wire512MiB。normal CPU600外部wall600、CPU550/560、AS16GiB、FSIZE4MiB、NOFILE64、CORE0、nice15及单核；worker收紧AS512MiB、监督wall575。只声明逐进程限制，不宣称aggregate cgroup。

正常MAX_FILES16不能直接容纳26项。因此22科学源组成带逐文件manifest的70904B ZIP，再加原B、global合同、batch合同、protocol，共5个平坦私有输入。prepared大小依次1,512,763 /1,508,728 /1,512,748 /1,508,713 B，总6,042,952 B；每批<8MiB、每项<4MiB，normal ZIP_STORED bundle的9MiB门仍由原router核验。

manifest模板遵循hepta-private-input-manifest-v1。ROG路径是未stage计划，UID/单链接/逐级no-symlink/0600尚未实测，不把模板当正常准入。artifact允许有界多层相对路径，输入name则必须平坦。

bootstrap从HEPTA_PRIVATE_INPUT_ROOT核绑定字节；同一ZIP用BytesIO解析，严格成员名单/逐hash/create-only私有目录。ADMITTED_PROTOCOL_SHA256=None直接拒绝。真正执行前另冻结normal请求/分配身份、实际Python及distribution集合，产生新的admitted protocol SHA和entry源码。不能把q40本地runtime身份当作Colab资格，不能复用两个旧UNKNOWN科学请求。


## 终态与部分进度

单批分别记录 make/verify 的 attempted、returned 和通过 source 核验的记录数；ledger 写成功并 fsync 后才递增 fsynced 数。计算已经返回而验证或落盘失败时，前面已观察的计数仍保留。每行最多 2048 B、整 ledger 最多 4 MiB；512 行批最多 1786 个事件，单行上限粗和为 3,657,728 B。失败时可辨认的 fsynced 前缀与整个文件的身份分开，不把不完整尾部当已持久事件。

完整 source 22 文件、外部 protocol SHA、原 B 与两份合同都有前后身份核对。监督器沿用已审的 PDEATHSIG、只处置自身且尚未 reap 的进程、受控进程组清理和唯一 reap；原 process CPU / wall 门仍保留。退出 0 还要求 cache/ledger 的原字节身份、105 对完整、全部 Work 与计数准确对应。worker 只写 COMPLETED_SOURCE_BATCH_PENDING_EXTERNAL_RECEIPT，不给自己签发外部科学完成准入。外层正常请求的明确终态与独立检查完成以前，不能把批 cache 交给 source-completion 接口。UNKNOWN 只能保留已确认前缀，不自动重放。

physical_distributed_workers=0 表示未进行多运营商或多机器分布式执行；实际执行将有一个受控计算 child，不能把这个字段解读为没有进程。新批次也不把原 q224 data-only UNKNOWN 更改为完成。

## 后续独立阶段

四批完成后仍需冻结并独立核验每父两批的 host 求和与完整 M cache。source-vs-cache 残差、精确 Gershgorin μ、非零 prior 的 g/c 和 λ 只最终加入的规则不变；本次真实输入恰为零 p/d，不将一般接口简化成只支持零先验。当前尚未执行四批、合并、真实候选残差或模型接受检查。root 对同一原目标的 source-only 严格收益上界，是收益判断的独立证据，不替代这里的源、跨块与组成工程资格。

公开源码只描述合同与实现，不发布原 B、原私有数组或完整私有 protocol。原始 B 依赖固定到已存 Library 的恢复归档 SHA 0ca3e1cfb4dd2e8b19d34b427292a3b12307e8ef936a605d3dca8392b519e183；本准备归档不重复存入两份 NPZ。旧云模板保留。若采用 ROG 备用，必须另有正常 H 资源合同和真实 runtime/host 绑定，明确不是 Colab private profile，不通过更改布尔字段自授执行许可。
