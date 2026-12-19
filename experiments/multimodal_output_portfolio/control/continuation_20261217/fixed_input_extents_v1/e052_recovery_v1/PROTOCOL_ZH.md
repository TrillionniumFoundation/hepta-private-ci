# e052 单个完整 extent 的独立恢复契约

源候选：1bf7fc3aad9ee72195bfeea95262d04b06e2fed4，172行/10491B，SHA256 d609a9a90348012d403f1e64dc832f6085949845c7f98ccb2bb29102a4c5be70。
作者未运行、AST/import、H mutation、网络下载或修改任何ref；此为新阶段，待独立peer与ROOT审阅。
原phase4 job1a28aa50ba7-774e-6349已经正常failed/exit2，非timeout/cancel，完整durable终态4cc2d15961151aea4ff1517a108fbb1873466d6b。
原receipt422616efeeeaadcdf25929e670e2baa51a190b0d，40425B/SHA3669d01d4da5388c1c2bd4defbbaa6ea336a3652e8d151f60e88df9deab8b00c。
本候选硬绑定这些实际原件与独立failed record；不会把正常H原JSON解析说成再次认证控制平面。
ROOT须在派发前独立核原H身份、失败状态与完整正文；原status和receipt在新输出中逐字保留。

## 1. 唯一选择与额外成本

固定plan8e79b282d38ca272c06632b23b1fc5e020213cd4保持原字：31对象、306canonical extent、20个原phase不改。
仅选择模型e052：901666127..910054734，8388608B；原model全长1488915288，revision和最终LFS不变。
原失败写入7340032B的extents/e052.partial不读取、不复用、不删除、不覆盖、不计入新覆盖。
原phase4另外15完整extent保留原位置和身份。
本次额外网络正文预算恰8388608B，独立正常H外层900s，是一次事前明确的恢复阶段。
原计划的canonical coverage数量不变；实际HTTP尝试和成本须额外记录，不声称原20阶段一次全成功。
没有隐式重放原phase4、自动retry、200回退、fallback URL、后续phase或再次失败自动续跑。

## 2. 冻结定义与新独占输出

平铺源位于/home/qian-qi/HeptaRuntimeTasks/ndu-fixed-input-e052-recovery-20261218-v1.py。
新输出为原固定extent TASK下recovery_e052_01；mkdir独占成功后才HEAD，存在即拒绝。
先O_NOFOLLOW/full stat核实际phase_01/source.original.py完整19194B及SHAab33，再以非__main__定义c34全部函数。
显式重绑START/DEADLINE/TASK/OUT/R/CREATED/META_BYTES/META_FILES/META_LOCK；旧main不调用。
frozen_helper仍核原fab5同raw并只导出五个只读函数，本阶段checkpoint不继承旧启动时间。
本owner只调用原probe一次和原transfer一次；该transfer沿原HTTP、写入、fsync、rename后路径与独立disk hash原逻辑。
全部save只写新recovery_e052_01，包括新records/e052.json及head_07.json；原phase4不写一字。

## 3. 正常HTTP与完整性

模型HEAD仍原官方匿名HTTPS/默认路由，最多原有4个redirect；强ETag、完整全长、identity与原权重ETag核。
唯一GET为完整8MiB原区间，要求206、精确Content-Range/Content-Length、同If-Match/强ETag、无TE、identity。
网络逻辑请求各一次；合法redirect不当作retry，request_attempts保真实次数。
成功写入字节才更新stream hash，失败partial真实路径保留；非完整盘验不标partial_identity_verified。
完整块fsync、rename立即记final路径、chmod444、再独立全盘SHA/Git/MD5及前后stat。
每extent新SHA只是完整段身份，完整模型最终LFS仍必须由独立assembler验证。

## 4. 资源、回执和验收

900秒正常H外层/840共享检查点，1GiB cgroup/CPU100/nice5；网络并发固定1。
不改profile、RLIMIT、凭证、代理、路由；完整权重FSIZE仍必须容1488915288B。
磁盘沿旧计划所需payload+1GiB余量，再加8MiB恢复块，仅观察无预留。
metadata每件≤256KiB、累计含最后receipt≤1MiB；真实硬取消可能缺完整receipt，不猜成功。
输入source/producer/helper/plan/prefix/原failedreceipt及record结束前再次逐字核对。
新schema hepta.fixed-inputs.extent-recovery.v1，source/producer身份、原失败身份、额外成本和新transfer全保留。
成功需本次新H succeeded/0、业务complete=true、e052唯一完整记录和full disk identity；旧H仍failed/2。
只为assembler补canonical e052映射，绝不将原phase4 receipt改成complete。
full_model_verified/all_epic16_verified/model_loaded/encoder_accepted/science_executed/automatic_next_stage始终false。
assembler旧eed59门保持原样，另行静审的明确recovery映射增量才可使用本阶段实际原件。
