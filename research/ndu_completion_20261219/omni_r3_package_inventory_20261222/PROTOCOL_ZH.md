# R3 原资源包成员差异：一次只读诊断候选

R3 已实际 failed/1，原科学与20.4893935秒失败结果不改。整554,620,639 B官方Torch wheel已完整SHA通过，随后provider package集合门拒绝；原代码未保存missing/extra，尚不能判断这些成员差异的性质。已保存官方RECORD无任何pyc/__pycache__成员，不能归因缓存过滤。

本候选只在仍owned且官方reconcile确认bound的同一v3资源运行一次；不新allocate、不重交原R3科学，不修改provider包/RECORD、不import Torch、NumPy、CUDA、模型或加载权重。若原资源已释放则停止，不能自动新建。
源码须先由根代理完整审核并发布、回读，再通过官方原research-3600s-128m-v1 profile提交。该诊断单job wall=60秒，程序内部35秒alarm；控制命令等待与fetch/release时长另记，不混入R3科学时长。

输入是此前保留且与本轮完整wheel一致的官方RECORD（1,308,978 B、SHA7da81e0d…）派生的12,171个package名称；不从新数据或真实模型结果选集合。builder仅stdlib CSV/压缩/AST/字节准备，无候选import；其完整输入SHA和表SHA固定进源码及manifest。
执行仅列出固定torch、torchgen、functorch普通目录；记录真实regular文件元数据、忽略缓存列表、nonregular列表、missing/extra及其是否出现在installed RECORD。额外文件仅在单件<=1MiB、总<=8MiB时保存SHA，其余明确未哈希。不读取任何设备/链接目标或包目录以外用户文件。
保存原installed RECORD全文（单件<=8MiB），以便区分provider安装记录与已验证官方记录。完整集合拒绝门不被本诊断取消；诊断completed仅表示信息收集结束，不是Torch/ABI/Omni资格通过。

只声明2个科学工件：torch_package_inventory.json、torch_installed_RECORD.txt，分别<=8MiB；stdout仅摘要但保留missing/extra，所有异常与非零退出保留。未开始任何候选实际执行。
结果必须通过原H请求/终态/双EOF和provider实际exit核对；不会用本地控制exit0替代云端科学终态。无自动重试。
拿到差异后再决定R4修复，不能仅把任意新hash/额外代码白名单化。R3原105件/1,877,588B archive与释放失败/只读reconcile原件完整保留。

`provider_package_files_written=0` 仅指原 Torch 安装树零写入；本程序在新作业目录写两份声明结果，二者不混同。
