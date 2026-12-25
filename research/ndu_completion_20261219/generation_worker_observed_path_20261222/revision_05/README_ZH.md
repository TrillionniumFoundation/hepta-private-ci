# Worker v5：回执字节比较的独立后继

只在新根 /home/qian-qi/.cache/ndu-generation-worker-observed-path-validation-282018167c22-v5 物化，45 payload + freeze 共46件。
SOURCE_FREEZE SHA256 为 64ab0bdc91db301295c0dd7aca8d32dae95ea2258f71ba9bb1e91e91749ccee9。
MATERIALIZATION_MAP 给每个 create-only 目标的完整 blob/bytes/SHA；NORMAL_REF_REUSE 定位35个未改运行文件的普通 ref 来源。
10个运行文件相对v4有明确差分；其中7 Python、3文字/绑定。全部Rust源和原17项计划未变。
修正本身是 worker_checks 的1 hunk +4/−1；在正常返回分支以原writer格式重建完整字节，并明确拒绝非有限值。
原生六项通过与v4整轮framework0均保存。新run首末读v4完整RESULT/MF/receipt/两流，并保留原v1/v2/v3证据。
六根磁盘和第四精确旧unit进入原meter/observer；预算不变。无新的owner、无网络获取、无宿主写入。

Root先核 SOURCE_MANIFEST/BLOB_INDEX、普通ref与独立源审，然后按 REQUESTS 模板填当前AUTH和一次H。
独立八子进程receipt fixture是另一个固定验证任务；其source/readback/独审不等于实际通过。
本包所有新执行字段null，不能借v4六项原生成功预填worker/borrow/memory通过。
完成要求仍是本次17名与8条完整命令、真实integration/lib-test两产物、原有所有来源/闭合/输出门。
不重新运行历史proc6/finish5/copy3，不将任何有限fixture推为physical MAC/decoder/full policy law。

原完整v4失败发表：527df251dd719ec4f5a8886b9ef6edecd2742fd8。
本次仅源码字节、JSON与零fuzz差分检查；没有AST/import/Cargo/H/模型/Native运行。
