# HIA generation admission：独立 V2 实际读报

唯一新 context 使用900秒总预算、10秒 native、256MiB、1 candidate、model_tokens上限0。原300秒任务的 E_HIA_BUDGET 与未知调用数保留；没有修改旧 context 或补跑旧 evaluate。

## 实际结果

16个固定六u64案例在同一native产物上作baseline/candidate各一次测量，分别16调用，共32。另外各16个VM参考案例，共32；VM不算native。全部四路返回相同，无mismatch。u64原字节保留，读报用Python任意精度JSON解析；表中大整数另以十进制字符串呈现。

原 metric=artifact_bytes，baseline=candidate=13720，outcome=unchanged，没有adopt，不声称性能提升。基线native调用计时总和49,574ns、候选50,089ns；单次、0warmup且含ctypes FFI，不能作为速度胜负证据。两native子进程墙钟合计424,812,868ns，VM子进程墙钟和为1,002,514,814ns；原报告另有reference_wall_ns=1,003,749,960ns。这两个原字段不强行等同，差1,235,146ns仅记录，不猜未观察的内部归因。

## 证明与成本范围

实际 canonical Core 与 authored Core 逐结构相同。core_admission、encoding_check、独立lowering_refinement三项各自proved；完整假设和未证义务随原件保存。lowering_refinement只针对已声明的无环、无符号标量x86_64/ELF模型；未证明整个HIA语言、真实硬件/调用者/loader、全部资源或侧信道安全。

完整费用ledger包含7,470条历史记录，原1,656,461B逐字保留在private_raw。公开只投影本次6个可由request_id唯一关联的评估前请求，以及官方evaluation/子进程成本。全局未归属discovery/read成本不强行摊给本任务；external/model/discovery等未知成本仍null，full_search_cost_complete=false。嵌套native、VM、evaluation与controller墙钟不能重复相加。97.706秒控制流程含编排/轮询，不是native执行计时；后续只读收取不在已冻结ledger快照中。

本读报不把原300秒失败的case/native未知改成0，不重跑任何模型/native或16例。原工具完整回执与全局费用账保持私有；公开保留非改写测量、单项证明范围与本次安全状态投影。
