# Worker warm v7 交付
本包是独立 source-only 后继。Root 唯一 host/H/ref 写入者；作者未执行任何候选、Cargo、H、模型、AST 或 import。

## 固定消费
- 新 source/transport/output 根：/home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v7。
- 继续使用 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v6/checkout_v1、dependency_run_v1/cargo_home、target_v1。
- 最终 SOURCE_FREEZE：20403 B，dac4aee0b447ae31d3c8e718b4698eb2ce0d0523d62962ae28ebb0f9be0a167f，blob e83aa7667a4516a54814ca4a8c2c3691461cd619。
- MATERIALIZATION_MAP：blob 9720b6b611c15fe8969abf955979a134e8646f57。保留原 relative/destination/blob_sha 字段；只物化57件小源，共1781759 B，不复制原 checkout/cache/target。
- REQUESTS：blob ba23abe27f84ec0eb9a289977e2b126d7f5de903。Root仅填新 AUTH 的 source_freeze_sha256，整体真实 AUTH SHA 进入唯一请求。
- 原40名称计划完全复用 v6 FIXED_CASE_PLAN，已从正常 ref 全文核同。原六个已过 profile 不提前计入本轮。
- 46运行件原字复用：34件沿用旧完整normal-ref记录，12件本轮固定normal-ref全文140220 B及Git blob核同；不是把孤立blob当普通分支发表。

## 首批缺口与最终修正
首批 CORE_INDEX 011774390a174bd6eed0059e00ead4a4851a2212 保留；FIX01_INDEX 75ef7c4aad7fbcb1761eefdd495421a306fb4bb0 只给 protected inventory、output inventory、tree inventory 加原异常重抛。
最终 warm_state=5304eae3b7d072960c148fc28802ec9d9aaa770a、worker_build=f3cfb5b124a1fcb67ed19ad6c96ceadb308641ac、byte_inputs=b9cdfa70ca1b341ba9b87861627685535af2f22b。不得换回首批三旧SHA。
最终六原Python25hunks+79/-51逐字重构；新warm222行。Owner/checks/audio、Cargo/tests执行段及finish原字不变。

## 边界
原v6实际 H1/六profile通过、compile被旧根变化终止、process_group_absent=false保持。
当前真实字节/完整受保护库存可核；同UID不可读cwd明确unknown，unit not-found不代表全机无writer。v1–v5本次metadata不变门仍拒绝变化。
全部八根计量；v6+v7合计12GiB、总20GiB，原1800/1680/1760/1500秒、4GiB/CPU200与8GiB读/8MiBmetadata等帽不变。这些上限不保证完成。
本包不宣称已编译或已通过40项，更不宣称物理音频、decoder/full-law或HIA全后端闭合。

## 读取/发表
SOURCE_MANIFEST列全部固定运行与支持文件；PUBLICATION_PLAN把新建内容逐组限制在499实际行以内。NORMAL_REF_REUSE指向46原件，Root最终仍核正常分支全文与实际stats。
CORE_INDEX/FIX01_INDEX/SAVED_PARENT_JOIN是精确历史差分和范围记录；本次runtime以最终freeze/map为准。
