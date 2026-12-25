# seed 1103 六个固定终点与共同基线：保存列准入核查

## 结论

六个训练终点都能接回同一原始 18 参数起点、同一 1078 个训练上下文、同一保存的 512 上下文子集和同一 600×64 批表。本次逐项比较了六份实际 parameter_before，18 项全部相等；四份外层 profile 的原始 train/generator/actor/cohort/model/common pins 也全部相等。

当前七列尚不能直接形成四约束有限列 LP。已保存且完整的四指标列只有共同初始基线与 sameμ600。mean600、full-root600、raw-selected600、CV n1、CV n2 的历史逐行表都没有 pixel。旧文件和结论保持原样。Root 已明确授权对这五个固定终点补一次四指标评分；本审阅没有执行该阶段。

## 固定公共身份

| 对象 | 字节 / SHA256 |
|---|---|
| 原 train.npz，1078 行 | 211074 / 912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5 |
| 原 generator_1103.npz | 63135 / f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5 |
| 原 actor_1103.npz | 13456 / 3bd5b97faaf6f344350d8eed2006311025500e91ba56836fee80904f73b58918 |
| 原 C512 data.npz | 101091 / 1acfc1baaf0c969c411521ea559f0c4526ea7c4b30f273c40efb4dbaec986c47 |
| P1078 已保存 ID payload | 8624 / 97a526e6d5ce46623589d3f6011e56f9ff39f3678794a16b25d27768baf6b864 |
| C512 已保存 ID payload | 4096 / 7cad6a27ab0585a3270778f1074010cbe20817e7e434bbfac1aa36580fd38c83 |
| 同一批表 SHA256 | a2e6554ac42e14a717424757aa9cdae593bdb6251eb8a1beca990f10a25dab32 |
| 同一 model.py | 10136 / 0bb7226a00ab257126227f1a4bbece4f33d604c3db7c15425255ea7bf4a82f16 |

共同设置为 seed 1103、joint、η=5、原每 MAC 费用 5e−6；θ 与 actor 的学习率、Adam、原600步合同均由原实际记录保留。本次只比较已保存终点，没有重新选 seed、步数、checkpoint 或外部数据。

原 C512 是已知训练域子集，producer 逐成员核过 x/target/label/id 与 train 前512行相等。新评分仍必须解码真实 IDs、按 ID 建立映射并与保存基线顺序相接，不能仅凭“512”或行号相等。该子集不称未暴露 holdout。

## 七个列的实际保存状况

| 列 | M / Q / MAC 逐输入 | pixel 逐输入 | 来源与准入 |
|---|---|---|---|
| 共同初始基线 | 有 | 有 | sameμ initial_training.npz 118782 B；旧三端点评分 initial.rows.npz 为另一已有表 |
| mean600 | 有 | 无 | paired 后评分 mean600.rows.npz 77221 B |
| full-root600 | 有 | 无 | paired 后评分 moment600.rows.npz 77223 B |
| raw-selected600 | 有 | 无 | 原 final_training.npz 77280 B |
| CV n1 | 有 | 无 | 原 final_training.npz 77271 B |
| CV n2 | 有 | 无 | 原 final_training.npz 77272 B |
| sameμ600 | 有 | 有 | final_training.npz 118737 B；已经独立保存值验收 |

完整表、模型 NPZ 的 bytes/SHA、六份 parameter_after、每列缺失字段和相关 immutable ref 均在 COLUMN_CATALOG.json。各原 manifest 中的 optimizer、journal、sampling state 并非终点四指标表，未因它们存在而把 pixel 标为可用。

五旧列的共同评分函数 train.score_training（15367 B / 53d3622879177e38958c963c80ee84292b8449aeb22516974d114cf8c027b808，blob 2a953759ed032f5443c8afad7938b97fc77ef81e）只收集 utility、quality、macs、route_mass，以及 root 模式的 root_moment_eta5；最后附 id。CV 的 full_score 直接调用它。完整初始表在 raw、两个 CV 与 paired 后评分中的 SHA 都为 7a328da0c97a1281dfc517278605616e2426d55cb48aa8a99df8b04f17a4ef7f，提供额外的完整旧表同字节证据。

model.reward 的定义是正确 token 指示量乘 (1−pixel error)。错误 token 的 reward 恒为零，因此改变其图像误差可以改变 pixel 而不改变该叶 reward。仅凭 quality、utility、moment、cost 和 route mass 无法恢复完整 pixel 表。不能置零，也不能把 1−Q 当成真实 pixel；理想值中的上界关系不构成等式。

## 已有完整两列的恢复边界

saved-endpoint actual 的原 ref 为 6b4a55ebeecf0f040a9ed581f4c45ac210dba96b。其全部512顶点表明 sameμ600 相对共同基线的 pixel 与两种 MAC 支持均严格为正。于是只在“初始基线、sameμ600”这两个完整保存列上，任何给 sameμ600 正质量的上下文独立策略混合仍违反 pixel/MAC 约束；只剩基线端点，不能称新收益。

该结论只覆盖两个已完整的保存列。五个缺 pixel 的列没有被证明不可行，也没有被准入为可行。参数插值不是策略列混合。真实 dispatcher 的运行、内存和 MAC 成本尚需单列，不能由保存表线性组合自动推成零成本。

## 已授权的最小补齐阶段

固定顺序：mean600、full-root600、raw-selected600、CV n1、CV n2。每点从既存 generator/actor 导出加载，核 parameter_after 全18项及原 normalizer/cost 布局；初始18项来自原始输入另核，无初始模型评分。调用未改的 same_mu_support.full_score → full_metrics，原批宽64、同1078输入和真实C512 IDs。

五次评分共5390个上下文、85批；源码费用式给出 3,484,268,480 linear MAC、1,724,800个叶 exp，以及187,642,320个已登记四指标 scalar 单位。0 backward、0 update、0新随机抽样、0新root log。初始基线和sameμ600完整表只作保存值复用。

新文件同时保存四指标、原raw MAC、route mass、IDs与完整每批work。旧 M/Q/MAC/utility/route_mass 按逐输入 F64 bytes 比较，所有差异的下标、旧/新字值及最大差异另存；不同函数记账路径不能预设逐字相同。差异不是对原结果的覆盖。是否可以与旧两列共同组成严格一致表，应由这些实际观察决定。

## 读取范围与未做事项

本轮完整读取并保存身份的是固定源文件、完整 JSON 原件及其无损 base64 载体。18个固定 blob 再次全文读取相等；两份 sameμ 大 JSON 沿用本线此前已完整核到的原始文本。READ_IDENTITIES.json 逐项列明范围。

本轮没有解压各历史 NPZ、没有读原数值 payload 后冒称重算，也没有执行 Python/import/AST、模型、梯度、训练、H、宿主写或 Git ref 写。NPZ 保存字段的结论来自精确 producer 源与真实 manifest。下一评分入口必须实际读取完整 pinned NPZ 与 ID，然后才能生成新增完整列。全部原负结果与来源保持不变。
