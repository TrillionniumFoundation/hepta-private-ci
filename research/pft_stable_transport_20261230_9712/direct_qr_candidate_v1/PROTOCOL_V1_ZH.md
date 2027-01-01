# 固定联合候选的单次 QR 构造对照 V1

## 问题与验收

实际精确 Schur 求解已给出 rank76 的共同可达系统，并完成228条严格等式、共同dual和最小能量检查。本次检验一个具体效率问题：对同一固定系统，用稳定的浮点QR直接构造，能否写出与已验精确解RNE完全相同的1536字节？

新数值候选单独保存。每个F32词逐字比较；只有全部384词相同，才可通过相同输入和相同候选字节继承此前192条存储保护门的结果。不同则如实报告不同，不能继承门或将参考词填回结果。无native forward，因此不赋予实际生成/EOS或泛化成功状态。

## 独立构造

输入为固定86463 B AFFINE_INPUT_V1.json（SHA256 1493473a19acb2b07bc610bb47decb32737fb02f413c2a5584f98530bdcda316）。其中42008 B capsule固定为77123e39b9c719feade371e0182c0c6e18ced7ede7f1312236c71673b7aeb8d8。

按原顺序读取32旧保护、12teacher、32新曝光保护，组成X为128×76；父行P为3×128，D是记录的36个规范F64十六进制字串经float.fromhex准确恢复的值，放在右端的teacher列，其余列为0。F32输入升为F64精确表示；这里只构造数值近似解，不称得到新的实数严格解。

一次列主元economic QR满足X[:,piv]≈QR。一次三右端三角求解RᵀU=B[:,piv]ᵀ，再作Delta=(QU)ᵀ，绝对权重P+Delta，最后384词存为little-endian F32。代码不使用正常方程、不调用旧有理数solver或旧候选构造函数。对角线比值只是观测，不是条件数、SVD秩判定或误差证明。

参考1536 B文件的SHA256为3b02be7c8a3504e9b51f84e45128973757061883c976f5b83a06f52c9b62d4a7。参考只用于最终比较，不参与QR、三角求解、参数构造或F32转换。输入lineage绑定实际提交5bc7574808480b593d7b2584a34b828c21eee427。

## 固定执行预算

- 科学子进程一次。Python3.13.5，NumPy2.2.4，SciPy1.15.3；无需安装。
- 1个允许CPU，nice至少15，六个数值线程环境变量均为1；记录实际进程线程数。
- CPU软/硬29/30秒，AS1GiB，wall40秒；超时只清理本次子进程组，退出须wait4确认，异常路径统一进入有界 finally 清理。
- 每文件最多1MiB；输出为create-only目录，源/输入前后SHA一致。
- QR1次，triangular solve1次，构造矩阵乘1次，浮点残差诊断乘1次；无自动重复。
- 0模型、checkpoint、分词、反向传播、新精确求解或旧科学重放。
- 384词F32转换是本实验的新转换，不以已完成的精确RNE转换替代；两次结果逐字比较。
- 不做循环benchmark、warmup、调参或选择最佳重复。

## 成本口径

完整子进程CPU、wall观察和RSS来自外层wait4，包含解释器/科学库启动、全部读取、构造、比较、序列化和退出。main中的import、构造、比较计时为分项，末尾entry_cutoff明确不包括最终JSON/退出；外层自身费用单独截止记录。

直接QR是浮点候选构造，已完成的精确Schur还承担严格可达、dual和能量证明。因此单次观测可说明此固定候选有无便宜的字节等价生成路线，不能当成同一工作负载上的通用solver速度比。全部方法仍需首次特征forward、目标选择、后续native验证及任务收益的费用。

## 留存与状态

保留INTENT、RESULTS、F64绝对行3072 B、F32行1536 B、完整stdout/stderr和外层终态。源码冻结后先静态审阅，再执行一次。完成状态区分completed_equal_reference、completed_different_reference与failed；比较不相同是有效观察，不伪装资源故障。候选不安装到活跃模型。

## R2 执行入口修订

外层使用 Popen(start_new_session=True) 与已冻结的 wire_process_cleanup_v2.py。正常路径和异常路径均保留已取得的 wait4 终态与费用；缺失 handle 或未确认终态时 CPU/RSS/完整 wall 为 null，并禁止自动重派。正常观察最多40秒，收尾最多5秒，父进程55秒闹钟。Popen 返回时 setsid/preexec 已完成；启动调用尚未返回 handle 的异常明确记录 launch_outcome_unconfirmed。

所有源、freeze、科学结果及留存读取均有显式 cap 与稳定 fstat 校验。后续读取或验收失败不清除已取得的子进程费用。QR、三角求解、两次矩阵乘及384词 cast 在调用前后记录 attempted/returned/validated，失败保留已完成部分。

外层命令：`/usr/bin/python3 -I -B -S local_once.py NEW_OUTPUT_DIR EXPECTED_OUTER_SHA256 EXPECTED_FREEZE_SHA256`。子进程为同解释器 `-I -B run_qr.py`，启用已安装的科学库。父 AS2GiB、子 AS1GiB；父限制不阻断子进程声明预算。SOURCE_FREEZE 包含六个源/固定输入文件，freeze 自身由调用参数固定SHA。

R2 仍为未执行源码。R1 的初审发现及修复记录保留，不能将静态审阅记作数值执行或资源资格。
