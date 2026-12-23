# 固定 initial 与 head8 的 eval 配对研究：源码阶段方案

状态：父任务已同意实现独立 fixed-checkpoint-eval 合同与无损 checkpoint 运输；本文件不是模型执行许可。当前新模型调用、旧 eval outcome 读取和新 eval outcome 读取均为零。

## 研究对象与可作出的结论

只比较原 phase_trainable 的 initial 与此前训练门已经选中的 head8。两个完整 checkpoint 身份分别为 a2059795… 与 90fab334…，均为 3,308,588 字节；初值、body、policy、非文本 head 与 phase flags 保持原实现。不会根据这次 eval 再挑 head32、joint1、joint2、步数或参数。

采用原 bank 中固定的 eval contexts 0–7。这些 contexts 曾被此前三臂实验评价；它们相对于本次 train-only capability 训练保持 split 隔离，但不构成整个研究历史从未接触的 pristine unseen 集。因此本研究只能报告这8个固定 contexts 上的后续配对结果，不以一次正值宣称人口总体泛化、独立测试集保证或全模态语义能力。

## 已逐字审阅的可复用接口

- model_bridge.restore(template, raw, layout) 检查整 checkpoint SHA、完整19块顺序/shape/offset、arm，并复制后逐字比较完整 raw 与完整 layout。
- bank_input.Bank.load('eval') 在打开 target/input/embedding 前按 split 选出8个 contexts；原 loader 的 target 解码用于 corruption 验证和评分。
- tree_records.batch 逐 context 调用原 build_tree，再调用 evaluate_tree，完整写76个输出、9个节点、73片叶和区间输入/结果。
- build_tree 参数只含 model、embedding、mask、shared_public；clean target、context ID 和 evaluator 都不进入 actor。生成内容的 decode 与 feedback 仍是实际闭环的一部分，不能为了计时或方便删掉。
- 原 run_worker.run 包含训练，proposal_worker.run 又固定为资格/训练和 train contexts 8–15；proposal_constraints.evaluate_batch 也固定了训练索引。因此新增明确 eval worker、config schema 和独立 reader，不能重标旧 mode 或假称旧完整 a16 已覆盖新执行。

保持原 phase_trainable、train_body=True、所有 requires_grad 标志和 build_tree 的原 no_grad 装饰器；不通过改成 phase_fixed、换 dtype 或替代 phase 前向来冻结权重。权重不更新由整 checkpoint 前后逐字身份验证。

## 一次实际执行的固定工作

先在无 ML 导入阶段验证所有输入、源闭包和完整重建 checkpoint；再在同一已资格 CPU 环境中按 initial、head8 顺序各运行8个 contexts。原 decoder、反馈、integer16 概率、费用和区间算法不改。

固定总量：2批、16树、1,216次 head emission/decode、144个 policy 节点、1,168叶；每树总质量1,024，每个 checkpoint 的8树混合总质量8,192。actor RNG 调用为0。原 initializer 只作为精确模板构造，seed 不选择、不重抽；restore 后的整身份必须匹配输入原件。

完整保留两 checkpoint、两原 layout、32个 eval targets 的身份、全部 used input/embedding 身份、所有输出媒体、原树、节点 F32、policy F32、integer counts、公共历史摘要、反馈记录和全部逐叶账本。head 原始数组仍非原 recorder 的输出；独审不会把 head 摘要当作实际 head 数组重放证据。

## 指标与解释规则

主要报告 head8−initial 的 pooled finite-cohort CE，eta=1。另报告8个 contexts 各自及全混合的 completion/failure、四模态质量、G、费用、reward、depth、text invalid/empty/长度。所有正、负、零值全部保留。

逐叶 G=sum(q)/8+min(q)/2，再按原 count 权重求期望；不得把 min 移到期望外。费用固定10/64、15/64、19/64。Q32 nearest-even 的单值误差不超过2^-33；两 checkpoint 未量化 CE 差的区间在量化区间相减后向两侧各扩2^-32。数值包络不是统计置信区间，pooled CE 不是8个 context CE 的算术平均。

新的离线配对 reader 对已生成的16棵树形成2×5个8×8表，共640格、9,344个逐叶目标组合。D为对角均值，B为56个非对角均值，Delta=D−B，全部表、cache与叶账本保留。交叉目标只重评分保存输出，不声称以替换目标重新运行了 feedback 或 actor。对角必须与本次原树原评分逐项精确一致。比较两个 checkpoints 的 Delta 时也不重选模型。

预期 head-only 不变量包括非head权重字节、state/policy/count及非文本输出字节；发生差异时保留全部并标记控制失败，不静默 fallback。包含文本 emission 的公共历史摘要可以合法变化，不能误要求全部 public_history_sha256 相同。

## 私有 Colab 运输的实际限制与表示

已安装 private600 合同限制1–16个文件、单件4 MiB、原声明输入总和8 MiB；provider ZIP_STORED 外包9 MiB、manifest128 KiB另有独立限制。source/ENTRY/config 的实际归属与计费还必须按当前原生源码逐字段核对，不能仅给主要三文件之和。

两完整 checkpoint 加 bank 达9,420,469B，超过8 MiB。因此预先声明一种无损表示：
完整 initial 3,308,588B + head8 的原 head0_w/head0_b 连续区间 1,118,464B（offset57,548，end1,176,012）+ 原 bank 2,803,293B，共7,230,345B。再加两个原 layout 各5,415B及最多16,384B重建描述，合计上界7,257,559B，余量1,131,049B。

包装只作字节操作：完整比较 head8 在该区间外的全部字节与 initial 相等；19块 layout 和除整checkpoint sha字段外所有 metadata 相同。云端先重建完整3,308,588B head8，再核90fab…和完整layout，完成后才可导入模型/restore/forward。原完整两个 checkpoint 身份和字节不被此表示替代或省略；运输片段另留精确SHA和复原回执。

profile 仍为 private-ml-cpu600-as16g-art96m-v1：600s wall、550/560s CPU、16GiB address space、4MiB FSIZE、64 FD、nice15、单CPU affinity。它不是cgroup总内存/CPU配额。原生输出仍26个用户声明+2 attestations，另完整2个provider logs；实际30件、所有SHA/CRC、原生stopped/after输入校验和两份完整durable副本成立后才能 collect。缺件、超限、身份失败、未知状态均 hold原owned任务；不自动新key重跑。

## 独立核验与实现边界

新 eval reader 在结果前冻结，完整检查源/输入/namespace、两个checkpoint、byte reconstruction、policy/count、全部codec与质量、叶/G/费用/Q32、CE和配对表。原 a16 仅作为输入 provenance，不能给新执行贴旧PASS。reader不导入ML，不再生成模型输出；不能声称重新验证未保存 head 数值的神经网络运算。

后续先完成 source-only worker/contract/reconstruction、精确容量清单、独立reader接线和必要的合成失败门，交root审阅并发布。实际私有输入片段身份、fresh provider readiness与唯一request完整冻结后，仍须明确一次执行GO。

## v2 源码候选与完整资源计数

本次候选独立目录保留 v1 的全部未执行原字节。v2 未改变两 checkpoint、8 个 context、模型/费用、数值阈值或结果选择；它增加导入前完整重建检查、两个原输入 ZIP 的完整字节后验核对，以及明确的源码和运输计数。尚未执行 packer、模型、合成资格或新的 reader。

计费按当前合同分别记录：六文件最多 7,257,559 B；私有 manifest 最多 131,072 B；7 个 ZIP_STORED 成员的 header 预留 2,048 B，外包最多 7,390,679 B，满足独立的 9 MiB 门。ENTRY 上界 262,144 B、其中嵌入 config 上界 16,384 B、展开源码闭包上界 524,288 B；即使将 ENTRY 已包含的后两项再保守计一次，合计也只有 8,193,495 B，低于 8,388,608 B，余量 195,113 B。这里不再次把整个 input ZIP 叠加到已计过的六文件和 manifest；报告同时给原生 8 MiB 计数和每项实际尺寸。当前上界不是已生成的具体输入包/ENTRY 尺寸，实际 build 必须逐项重新核验。

运行时 closure 计划 35 件：原 core21 件加其 SOURCE_MANIFEST，8 件 adapter，5 件 heldout（含新完整 manifest）。新 heldout_store 只把原始文件的总量门收紧到现有 streaming ZIP 的 95,944,704 B，并保留 3 MiB finalization reserve；原 create-only/fsync/manifest 语义不改。所有失败原始前缀和完整日志保留，缺件/身份失配/超过完整收件门不自动 collect 或 release。

新 cloud_runner 明确调用 heldout_worker.run，不调用原 run_worker 或 proposal_worker；reconstruct 在任何 Torch/NumPy/SciPy/mpmath 导入之前。两份完整 checkpoint 与 layout 随科学原包保留，前后均全 SHA 验证。模型计时、同进程累计 CPU、打包时间分别按真实测量口径记录，不把源验证/IO成本隐去，也不把累计 RUSAGE_SELF 当作纯模型 CPU。

新增每 context 的完整 CE 原输入及原 interval 共16组；每个 checkpoint 的584atom原 pooled CE仍由原 strict_batch 独立记录。所有并列单元、控制失败和负值留存；先完成全部原输出再检查 head-only 控制。资源/源码/原件的成功门不能代替独立数值 reader。reader 尚待单独完整源码冻结；其最终 SHA 必须作为具体执行 config 的外部 pin，不能拿占位值启动。
