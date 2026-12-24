# 固定严格候选的完整 USPS 外部分布复测：最小源码候选

## 状态与改动面

本包为 SOURCE ONLY；本轮没有 import、AST、资格执行、模型、LP、梯度、USPS 解码或 Git 写操作。
生产 runtime 只替换 source/usps_admission.py、execution/usps_upstream.py 与 INPUT_BINDINGS.json。
旧 admit 的三 seed 模型加载/12 NPZ opens 主体逐字保持；只调整其调用的来源和 slot 解释。
其余旧 endpoint、数据转换、q+、CE、费用、角色恢复、完整保存父检查与 owner 均复用。
有限资格另在本包 stdlib 入口执行，postanalysis 核暂没有未来新外部结果的 IO/真实 H 绑定，不能直接派发。
原 49 件 runtime 的新装配可复用 44 件旧文件、替换上述三件，再实际生成 RUNTIME_EXTRA 与 SOURCE_FREEZE。
REUSE_MAP.json 列全部 47 个装配前文件，旧生成的两件不冒充新元数据结果。

## 固定真实来源

三候选仅为 7103/k4、8207/k5、9301/k4，来源为原严格端点输出，没有改用后来的 staged 输出。
原科学 H 1a2a69c1e46-d253-18aff 保留 exit 1；原最后计数门 676 与实际 678 不一致。
原 final size/deadline 门未执行，准入明确要求这些标志仍为 false，不能补写原作业成功。
后续只读 H 1a2a6c99788-d253-190fa 实际 exit 0、完整、持久、confirmed 与双 EOF 承担其声明的保存证据闭合。
该真实公开结果已在 4a9bfeae5712d1fd00ea92bd4fed7f5a16a77b56 全文读取；本地九件副本已完整回读并与 Git 内容相等。
SOURCE_BINDINGS.json 保留每件公开路径、Git blob、实际本地 bytes/SHA。
只读证明本身没有重做数组数值/模型/LP/exp-log；它绑定原完成的数值检查，此范围没有扩大。
原训练域为 512，实际 16 trial、24 槽全部保留；3 首过选中、13 拒绝、8 首过后未运行。
上游 4608 reverse API 继续登记；当前复测新增 reverse 为零不构成 BP-free 结论。

## 两个来源不能合并

19 件机械复用文件仍绑定旧 8b38f606ac57d838c4e7658a47cf0aa11fe87aab 父源，逐件 origin/current 字节核验保持。
候选另外绑定 strict 源 45194c4f7a1bbd1c0cecd34248171d1e1da75936、118 件完整源树及原 input bindings。
原九份模型 pin 必须与 strict 原 INPUT_BINDINGS.old_inputs_unchanged.models 完全相同。
新的 33 个固定输入角色为 raw 1、机械 freeze 1、strict 源/输入/原 manifest/search 4、retained 公共证据 9、模型 9、候选 9。
所有角色路径不同，普通单链接、完整 SHA、首末输入身份仍检查。
候选必须在原 manifest 中；其 PROPOSAL 字节还必须等于 strict frozen/fixed_directions 对应槽。
proposal.slot 的 endpoint_evaluated=false 是 S2 形成证书的历史字段；新代码要求保留它。
真实五门通过来自原 SEARCH 和 retained 证据；不能将证书历史字段翻成 true。
完整 21 角色仍按原 MODEL_ROLES 与实际 STEP600 身份比较，只有 64 字 bias 可变，原 BiasEdit 半径与恢复门不变。
以上全部完成后才首次解码本次 USPS 数据。

## 外部评价与分类范围

固定已经曝光的 USPS2007 全域，三 seed 每个候选与同一 baseline 各跑完整 2007 行，不筛候选、不调 rho、不重排 ID。
标签只在实际 forward 返回后用于评分；原精确转换、checkerboard、source_label_minus_one 与 ID 3000000..3002006 不变。
保存全部 320 叶、q+ 字值、两端条件 CE、均值和全部负行；不使用 staged shortcut 或 baseline cache。
原 legacy 三门字段继续保留，明确仅为 mean conditional CE/quality/pixel，不能当作 root NDU。
新后置核按每 seed 固定物理 p=1/2007 对完整保存条件 CE 区间作向外 exp(-5 C_i)、顺序 sum/2007、原 ce。
这给实际 q+ uniform-root 的有效包围，不声称与直接 moment 重折叠有相同舍入图或区间端点。
新外部四门固定为 root gain 严格正、mean quality 非减、mean pixel 非增、mean path MAC 非增。
root 区间跨零为 unresolved；任何已确证的均值门失败仍是 rejected，不调整阈值。
没有计算外部梯度，所以没有外部 Armijo 门；原训练 quarter-Armijo 仅作为固定候选的来源资格。
新核重折叠全部保存条件 CE，并逐一匹配原 summary 的 conditional 均值区间，保留旧 accepted 字段的不同含义。
所有结果仍标 fixed_external_distribution_retest、previously_exposed=true、real_holdout=false、population_proof=false、production_adopted=false。

## 工作与预算

完整生产工作保持 6021 pairs / 12042 endpoints / 3853440 叶评分 / 4624128 Dense / 7784334144 forward 注册 MAC。
12 NPZ opens、24087 角色复制、189 数组卷、192 gzip 流、395 科学件与 401 总输出不变。
原 child/owner/final/H 为 1200/1320/1490/1500 秒，CPU 200%，内存/输出各 2 GiB，初始空闲 3 GiB、保留 1 GiB。
这些是原冻结工作要求/限额，不是本轮实测。达到上限保留 incomplete，不减少输入、换 key 或重放。
这是完整双端点评价账本，不能当单路径期望 MAC 或实际推理延迟。
后置 root 核独立需要 12042 次区间 exp、6 次 root CE；内部 COUNTS 合计保守限制 3000000，失败不伪装成拒绝。
后置固定 summary Fraction 每 seed 最多 20 个返回，16384 位上限；未来 IO 与真实新 H 绑定未完成，不假报可运行或已省时。

## 有限来源资格

qualification/provenance_cases.py 固定 43 项：4 个正例、39 个针对真实准入差异的负例，名单不能由结果改变。
它只读取固定 JSON 来源和保存字值；不读 raw USPS、NPZ、模型，不重新求 LP，不调用区间 exp/log。
覆盖旧 H 被改写为零、retained 缺 EOF/durable、伪造原未执行门、错 seed/k/来源/模型、丢负行/槽、坏字值/摘要和非 bool gate。
run_once.py 执行已完整核字节的 bootstrap/upstream/fixture，保留 __file__，不二次从未核文件装载模块。
Root 唯一正式派发；模板 120 秒、512 MiB、CPU 100%，内部工作 90 秒、最终 110 秒，输出最多两件/2 MiB。
源读取预留 64 MiB；16 个来源 JSON 各三次完整读取另预留总计 4 MiB，完成与未完读取分开，不把未知写为零。
必须结合实际 H exit 0、完整持久和双 EOF，不能仅凭 RESULT.passed；本包未运行这 43 项。
未来 assembly/metadata/source publication 还需 Root 正常绑定，新 SOURCE_FREEZE/实际 receipt 不在这里伪造。
