# Scalar allocator owner 独立修订审阅

ADMIT_CONDITIONAL_SOURCE_ONLY；must_fix=[]；actual=null。

唯一 owner：16,544 B / SHA256 18c530f2e634000727b2f7445ba8af2e27786a992dcfe92cae32a9506904f8aa。父 owner 为 01376d5b916d430ee3a279d2e3403454514c9264af818353a27eb1ce580a7885；数学 MF 为 70c41a4bf5576321b64c9423c7ead2112d172f5c9ba8d4814dc082cae41d5bdd。

全文读取新 owner、完整 7,903 B 差分、238 B 准备失败原件、INTERFACE/RESOURCE_CONTRACT，重新核两个数学入口。30 项纯元数据/AST/完整字节关系通过；11 payload+MF=12 件/82,104 B；完整 diff 与实际父/新正文生成的 diff 相等。本审阅者为数学库作者，仅对 root 的新 owner 独立审阅，不冒称数学库第三方 peer。

source_snapshot 正确读取 files；producer 返回字段 retained_after_result 已正确接入；saved 在独立进程仅导入 verify_allocator。数学 callback/read 均为 512 KiB，原数学 128 MiB、210 文件与 case/root 256 KiB 保持。owner Output/inventory 均为 256 文件名/160 MiB；成功 producer 至多 218 件（210+8），saved 自身 9 件，另留失败原件空间。写前非退款 tuple、O_EXCL、file fsync/完整读回/parent fsync 后登记均保留。

Clock 除固定报错字符串外与已审父版原字一致：work120/close30/absolute150，CPU90/120、AS768 MiB、FSIZE8 MiB、NOFILE64、单 CPU、nice>=15。完整 owner read/resolve 在 setup 后 try 内；关闭重入不延长最早 deadline。load_fixed 的普通 ValueError 虽在库 try 前，仍落 owner 外层 except，先 close，再保存 FAILURE_PROCESS 和 stderr，不依赖 AllocationFailure。固定源/输入全字在源包；错误消息保留上限1000字，本轮注册 load_fixed 拒绝文字均在此界内。没有声明保存任意无限 traceback。

saved 先核 root 实际 exit0/receipt/manifest/stdout/空stderr，再核全部 parent body、数学 pin/token 和最终 inventory 不变。角色完成不替换优化标签；BUDGET_HOLD 保留。保存关系和日志不等于 scheduler 独立执行证明；runtime=local/H_execution=false。

实际条件：root 固定唯一 pins，producer/saved 为两个 fresh 独立进程和分离目录；正常请求使用 python -B（避免冻结源新增 __pycache__）。root 单独保全正式 normal、外部 timeout、原日志/终态后才填写 saved review。本轮未执行或声称已核该未来 normal。

160 MiB/256 是每个 Output 命名空间硬门，不是两进程加源/日志/归档的联合磁盘 quota；owner 不造归档。硬截止可留下明确失败前缀，不保证所有 OS 中断都可完成保全。准备失败原件只是静态替换 AssertionError，不是候选运行。0 owner/数学/项目函数或 import，0 H，0 Git 写。

