# Hepta main 新增七提交增量复核

审阅日期：2026-12-27（America/New_York）。独立复核者：learning_literature。固定范围：`52232ed6968dfb1ab94af122ea11f635ae7b2725..c185339f0bdc1cfcd72ea3b63c2d217d32781984`。本记录只读审阅增量与执行小型测试，不修改项目源码、AUDIT 或 SOURCES，不生成 0.1B / 0.5B / 1B 大模型。

## 1. 应当更新的总体判断

本次 upstream main 确有实质进展：七个提交、42 个文件、15,284 行新增及 6 行删除，均在 `research/hcsn_foundation_20261227/` 和 `tools/hcsn/foundation_20261227/`。新增可持久化的 **1,438 参数紧凑数值 stem**、实际 HIA 原生 Q24 插值子算子及 Call/Risk 查表封装、冻结的独立数值测试、真实 head 编辑与冷加载验证、严格化的研究 checkpoint 准入。报告不能继续把 HIA 说成纯设想，也不宜只介绍三个巨大格点模型而忽略紧凑实现。

这些变动没有触及 production provider、普通用户任务 exporter、原生跨表示矩运输、真实多用户 Circuit、生产 PFT owner 或 Chain 采用路径。结构化数值函数的直接构造和局部编辑已增加证据；通用语义表示、foundation 能力、全路径 HIA、全局 NDU 净收益与用权重编辑全面替代 BP 仍无相应闭合证据。

## 2. 源码已新增的能力

### 2.1 紧凑基座改变了规模叙事

`compact.py` 的 `CompactProgrammableStem` 实际从校验过的 checkpoint 读取五个张量：35 个角色系数、20 个共享公式系数、9 个 ReLU 系数、1,372 个角色 head 系数和两个物理 profile 系数，总计 1,438 个 F32 参数。每次单角色事件最多读取 232 个存储系数。前向使用固定算术图及已有 HCSNCell，未调用 `program.knowledge_field` 充当候选答案。继承的 step、snapshot、head patch 接口使这些系数进入真实数值输出和 x/v/b 状态路径。

这正面回答了先前“把少量解析函数铺成十亿格点”的效率疑问：同一四输入、十四输出的已有知识可以紧凑存储并局部编辑。三档大网格仍有真实数组、插值访问与潜在的局部独立编辑槽位，不能称作纯 padding；其初始化却没有比紧凑规则多出新的语义知识。

`COMPACT_CANDIDATE.md` 报告的历史比较为：紧凑模型场最大误差 5.3644e-8、状态最大误差 9.5677e-8；场中位 38.402 μs、step 中位 739.398 μs。62,633 参数 smoke 网格未过冻结误差门槛。**这些延迟与历史完整状态误差只是已提交文档中的既有结果，本轮没有重跑计时比较。** 小网格失败不能推出真实三档大模型失败，紧凑对 smoke 优势也不能替代对三档大模型的同条件比较。

### 2.2 研究 checkpoint / head patch 准入得到实质加固

`model.py` 对全部 specification 元数据逐项比较 JSON 表示，拒绝缺项、额外字段和若干类型混淆；检查 compiler SHA 的格式与当前 `program.source_identity()`。`qualify.py` 把 compiler provenance 纳入通过门槛。head patch 读取上限为 1 MiB，拒绝重复键、JSON NaN/Infinity、错误 shape/dtype、bool/string 权重、缺项及未知字段；完整校验通过后才替换内存 heads/generation。

这里的 source hash 证明绑定到所声明构造器，不证明每个数值确由该构造器按科学协议生成，也不赋予部署权限。`load_heads` 明确保留旧 generation 回滚；这仍是本地研究恢复接口，不能写成生产单调准入、并发 parent CAS 或质量采用。

### 2.3 冻结数值基准与实际编辑已有更完整实现

新增 benchmark reference 不导入构造器常数或公式；固定测试为 1,694 个场输入、56 条历史 / 2,688 步、16 个非法输入，含折点与低预算区域。轨迹候选沿自己的前一步状态继续运行；参考仍共享原物理 solver，因此轨迹一致主要验证参数场误差传播，不能独立证明 solver 或通用语义能力。

新 qualify 路径在真实 F32 head 写入 `LEARN drive += 0.0625 × uncertainty`，检查 128 个独立输入、其他通道和 CTRL 保持、64 步自由状态变化、冷加载、旧 snapshot 拒绝、满秩冲突拒绝和精确撤回。编辑的目标是明确数值规则，不是未知知识自动定位，状态改变也不自动等于任务收益提高。

## 3. HIA：确有原生执行，但作用边界必须更新准确

仓库保留了 HIA / canonical Core、构建回执、测量字段投影和可恢复 ELF。归一化 Q24 算子计算 `floor((a*(Q-t)+b*t)/Q)`，输入限定 `[0,Q]`，Q=2^24。新 `HIAFieldTable` 从真实 AnalyticHCSNBank 的 Call / reset-corrected Risk 采样 257×65×2 的 uint32 表，133,640 字节；每次查询调用六次 HIA native lerp。完整超越函数、表初始化、隐式根求解、模型调度仍由 Python / NumPy / SciPy 执行，原 HCSNCell 的动态路径未被替换。

### 已提交回执所报告的事实

- `NATIVE_SUMMARY.json` 与 `NATIVE_MEASUREMENTS.json.fields` 保留 196 个逐输入观测：189 个返回、7 个原生 trap；两个 native_runs 为相同 baseline/candidate。outcome 为 unchanged，净优化收益为 false。
- 构建回执记录 direct x86-64 object 加 GNU ld 链接；共享 ELF 为 13,712 字节，导出 q24_lerp，未解析导入 abort。保留的 Base64 在本轮独立解码后得到相同字节数与 SHA-256：`1e2641a032a2dab4b0ddd262bcbce80ff1c9c512a15b4213c423792538a12536`。
- 历史本地回执的 1,000 坐标样本最大误差为 Call 1.1145600915041243e-4、Risk 2.45515775828542e-5；这是有限样本经验误差，不能称为连续全域上界。
- `adopted=false`、`full_hcsn_native=false`、`independent_native_refinement_proved=false`、`runtime_slot_changed=false`。checked multiplication/right shift 不在所用独立 native refinement profile 的接受范围。相同实现重发射的一致性也不是独立全语义证明。

因此报告 HIA 章节应改成“归一化插值子算子已原生执行并局部重跑；完整 HCSN/Cell 学习路径、跨 ISA 一致性和总成本优势仍待验证”。不得由一次 lerp 的性能或二进制大小推算系统 BP 替代收益。

## 4. 本轮亲自重跑与历史回执严格区分

本轮在 c185339 HEAD 下只执行以下低成本定向验证，相关路径的 git status 前后保持干净：

1. `OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v tools.hcsn.foundation_20261227.test_admission tools.hcsn.foundation_20261227.test_compact tools.hcsn.foundation_20261227.test_benchmarks tools.hcsn.foundation_20261227.test_hia_field_operator`
   - 实际 admission 6 项、compact 4 项、HIA 4 项均通过，共 14 项实际测试。
   - 同条命令中的 test_benchmarks 导入失败，原因是该文件使用 `from benchmarks import ...`，不适用模块式调用。命令总体 exit 1；不能将此次命令写成全通过。
   - HIA tests 实际加载仓库保留的 ELF 并执行 189 个合法整数输入、wrapper 非法输入拒绝、损坏二进制拒绝和 1,000 坐标真实场验证。原生 7 个 trap 的远端运行本轮未重新执行。
2. 按仓库 discover 方式单独修正调用：`OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tools/hcsn/foundation_20261227 -p test_benchmarks.py -v`，3/3 通过，0.129 秒。

合计 **17 项实际测试通过**；保留一次测试调用方式的导入错误，不将其误写为模型行为失败。本轮没有重跑文档声称的全目录 52 项，没有运行三档巨大构建或最终三档 qualification，没有运行完整 56 条轨迹计时比较，没有重新调用远端 HIA build / adopt。compact 测试实际在临时目录重建小型 checkpoint、核验冻结场输入和局部编辑生命周期。

## 5. 证据归档缺口

`COMPACT_CANDIDATE.md` 指向 `compact_checkpoint/` 与 `results/compact_smoke_comparison.json`，但这两条路径在固定 c185339 Git tree 和当前 checkout 中均不存在。该 research 目录仅有 24 个已跟踪文件，没有 models/、evaluation/、results/、compact_checkpoint/ 工件。大权重不入 Git 合理，但 6 KB 紧凑 checkpoint、manifest、比较 JSON 或稳定外部链接应可审阅；现有源码可重建不等于其历史比较原始输出已归档。

建议 AUDIT 把紧凑数值能力标为“源码＋本轮小型测试”，把历史耗时数字标为“文档报告，原始比较工件未随本次 tree 保留”。如后续需要引用为实测比较，应补存原始 JSON / manifest 或在同环境重跑并保留新输出，不能让文字中不存在的相对链接承担证据。

`ADAPTER_QUALIFICATION.json` 保留初版 6 项中 1 项失败；`ADAPTER_QUALIFICATION_FINAL.json` 6/6 通过，test_hcsn_adapter 源码 hash 发生变化，原物理 solver 与 adapter hash 未变。应保留初版负结果及修正来源，不把两个文件合并称为一次无失败资格。

## 6. 给公开 AUDIT 的精确更新建议

- 审计固定主线版本更新为 c185339，并明确 main 新增七提交的 narrow scope。
- 数值 stem 进展增加 1,438 参数持久化实现与真实编辑/冷加载；四坐标数值输入的能力边界保持不变。别再只用 0.1B / 0.5B / 1B 概括当前设计选择。
- 局部直接赋权/无 BP 章节增加“显式规则直接编译＋受保护 head 编辑”这类已实现结果，与从用户轨迹进行 ridge 拟合分开记录。
- HIA 章节增加真实原生 lerp、Call/Risk 表与已有有限误差证据；保留全 phase、全 learning path、成本与独立 native refinement 的未完成项。
- 报告验证分开写“已有仓库回执”“本轮 17 项定向重跑”“未随 tree 归档的历史比较工件”。不重复声称 52 项全部已由本轮重跑。
- 生产 exporter/provider、native 跨表示、组织净收益、独立用户扩大、新语义表示与 BP 总体替代 blocker 的完成条件无需放宽；42 文件没有触碰这些 owner 集成。

## 7. 固定源码身份

| 路径（tools/hcsn/foundation_20261227/） | SHA-256 |
|---|---|
| model.py | cd2572443d641e6f25f21bed336b62f7092391b8de53906c6587036fdcb0159a |
| compact.py | 4fd485899506d38ce8f35cd2080a186d55eeb1c179dcf06212a255327f87a5fa |
| qualify.py | 6fab3f267bcc54eabe91e680d2b0abc95998f779dc4464fb2b36f8a089b2b87f |
| hia_field_operator.py | 29f4e30a1206b93049dfa8f6fab832d47c9fa78e102e4cb9140588f9d4ff18a2 |
| test_admission.py | 3ad2d7105ebef7ac1b99668f02f18805d6993224c929f2ddc9913b6240eb320b |
| test_compact.py | 12db61e19a1d4d1f529e62b2f1742e360f5dcf036dc9d7d998cdefe3a9f9692b |
| test_benchmarks.py | dc70a68a44c604234034c37ddc3232a805ec6542cbca8429d165a19436589a51 |
| test_hia_field_operator.py | 5e11b1c16212ae5dcd2677312d07fc34954c7b40a7472157c4a84a785b760c92 |

此记录未重新核实本轮新增文献报告中的每一外部论文；之前 literature_notes.md 的原始来源核验独立保留。新增理论章节是研究解释/建议，不能由文献标题代替实现与任务证据。
