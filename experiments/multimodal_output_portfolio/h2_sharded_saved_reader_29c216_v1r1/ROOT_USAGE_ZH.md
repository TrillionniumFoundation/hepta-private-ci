# 根执行接线：独立 H2 saved-reader V1R1

根代理是唯一 source 安装 / normal / H / 科学 / Git ref 操作者。作者只交源，不启动本包。

## 新路径与固定旧输入

新 root：`/home/qian-qi/work/ndu-h2-sharded-saved-readback-29c21622-v1r1`。
源：该目录 `source_package`；输出父目录：`first_saved_readback_v1r1`；安装报告：`source_install_once_v1r1`。

旧 H2 math 和 source 路径保持 V3R1；旧 INDEX 原 SHA、旧 run identity、旧正常控制不改。V1 failed PLAN 的 request/key/output 不复用；四件失败原字与旧 source MF 留在 provenance。

## 源安装

根先只读确认新 namespace；必要时唯一 mkdir 请求。将完整本包 ZIP 和同字 `executor/prepare_install.py` 传到新 root。源安装请求只 create-only 写新 source_package 和报告目录；逐件完整 SHA/CRC/EOF/安装回读及 AST/compile 后创建空的 first_saved_readback_v1r1。

该包无实际安装或 normal 成功占位。最终交接提供 SOURCE_MANIFEST、完整 ZIP、已填 source SHA 的请求模板。只有 ROOT_BINDING.authorization 和实际 binding SHA 由根在准入后填入；不得复用 V1 授权的旧 MF。

## 执行顺序

1. 新正常请求只启动一次 `plan`，key 为 `ndu-h2-saved-plan-29c21622-v1r1`，仍为 300+60 work/close、420 normal、1CPU/2GiB。
2. 根读取完整 normal/receipt/PLAN/INPUT_FILES/INVENTORY_STATUS/小 ZIP。若失败，保存前缀，不创建成功 completion，不自动换点或拆片。
3. 只有真实 PLAN 完整通过，才用同源 `root_plan.py --mode requests` 生成固定 task 请求；这个 helper 不启动任何 H 或 reader。其 plan 请求仅作已执行参考。
4. 每个 task 按 PLAN 串行实际执行，保存 request/start/status/完整两流/receipt/小 ZIP。全部成功后，`root_plan.py --mode completions` 只索引这些真实原件，生成唯一 join 请求。
5. 最终 join 逐分片完整读回并作原全局关联与文件全集末检。不能用此结果改写旧 math、旧 1800s reader 或 V1 PLAN 的历史状态。

metadata helpers 仍为 CPU120/150、AS1GiB、wall180、normal240。源安装仍为 CPU40/45、AS256MiB、wall60、normal90。其他一切 caps 见资源文档和原字 contract。

## 异常与截止

R1 把工作 deadline 异常与 OSError 分开。库存文件归 runner 持有；超时后只在原绝对关闭期封存，原 primary error 不被库存 close 覆盖。新增阶段 ns / CPU ns 只是诊断；同一 CPU 上的调度竞争不被误报为 reader 数学耗时。

绝对 close 截止使用不可捕获非零退出。可能没有末尾 receipt/ZIP，不能伪造；只保留真正 fsync 的前缀与真实 normal 失败。成功则必须完整 inventory、全源/INDEX 末检、归档全字验证、receipt 全部完成。
