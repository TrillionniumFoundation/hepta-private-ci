# S1/S2 唯一派发协议（未执行）

1. 根完整审阅此目录源码与 MANIFEST；所有旧源保持原字节。
2. 从已有授权环境采集真实 stdlib runtime 文件身份；这是元数据阶段，不运行研究模块。
3. 准备 canonical 输入路径配置：
   schema=hepta.hard-mac.cost-input-paths.v1；
   data_path、baseline_root、old_frozen_root、models[7103|8207|9301][actor|generator|checkpoint]。
   INPUT_BINDINGS 必须逐字使用已发布 protocol_v1 的固定版本。
4. 对独立目标目录运行 assemble_preparation.py，一次 create-only；提供 manifest/runtime/bindings/cost-config 四个 SHA。
   output-parent 预先为 canonical 空闲目录，三个阶段子目录都必须不存在。
5. 按实际小于 500 行提交发布装配后的全部源码/配置/runtime/SOURCE_FREEZE。
   完整读取每件 Git 内容/blob 和正常 ref，保存 preparation-publication receipt。
6. 唯一派发 qualification：
   固定绝对解释器；-I -S -B -X pycache_prefix=<qualification-v1/owner_cache>；
   execution/preparation_once.py 的 root/output/cache/receipt/freeze-sha256/publication/receipt-sha256/phase 全部明确。
   H stable key、CPU quota=100、MemoryMax=512 MiB、timeout=120 秒一并冻结。
   不提供 input-receipt 或 qualification-receipt。
7. 根读取原 H 实际 status 与全部 stdout/stderr EOF。
   只有 H actual0、complete/durable/confirmed、双 EOF、parent0、child0、ECHILD、
   所有有限资格与保存输出复核通过，才能发布资格并生成 qualification-publication receipt。
8. 唯一派发 costs：
   同一已发布 SOURCE_FREEZE；phase=costs；固定 owner_cache；
   增加 qualification-receipt 与完整 SHA；外层 900 秒 / 100% / 512 MiB。
   父端额外代数复核仍在这一总预算内，不能单独偷偷重跑。
9. 实际 S1 完成后，根发布三 COST 与完整结果/费用，生成 cost-publication-receipt；
   不能只有 child0 或三个向量存在便进入 S2。
10. 唯一派发 directions：
    phase=directions；qualification receipt 和已发布 cost result receipt 两组路径/SHA均提供；
    外层 1200 秒 / 100% / 2 GiB。
11. 读取完整实际终态和所有失败/未决证据。
    S2 必须经父端独立 primal/dual、候选字值与输出复核，随后由根发布方向冻结。
12. S3 需单独完成模型端点接口与正式派发准入；本目录不能直接启动 S3。

receipt 不是凭空填入的“承诺”；每个 actual 字段来自已经发生并完整读取的原始回包。
发生未知 outcome 时只查询原 stable key/job；不得换 key 重放科学阶段。
资格失败、S1/S2 不完整均保留原目录/原 H，不删除、覆盖或改门包装成通过。
