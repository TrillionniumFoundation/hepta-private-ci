# 固定 joint76 直接 QR 候选：V1 / R1 独立静态审阅

## 1. 当前结论

数学和列置换接线通过静态核对；**R1 尚不应派发**，因为 owned child 的异常清理/终态收取及失败成本留存仍有缺口。下文给出必要最小修补，不要求重跑旧科学或新增资格框架。

已全文读取 V1 的 run_qr.py、local_once.py、协议、freeze 和 ROOT_STATIC_REVIEW；读取 R1 的全部新元数据及精确源差异，核对新增 canonical F64 hex 解析后其余源码字节不变。两份 data 文件仅按 Git tree 的 blob/size 和源码中固定 SHA 读取身份，未获取或解码实际 capsule、数组或参考 binary。

V1 tree：f143439125010744a826e931f5d92e97d18f4355。
R1 tree：e58e69df0ad1612efaef694f93ae10ed12fbbb1d。
R1 driver：9,583 B，blob f6a0f8b00cd3a79427862444c25717acf1476201，SHA256 8fa1050c6d58b10ba30ecffa8a67308292076183612b858e3514feaec59d2fa2。
outer 仍为 7,180 B，blob eaded16e7e125ac0c3ce4bd14f32f99429636b0c，SHA256 380dd4a5ea3dd05d7c09043f31088f3efb1d16c047849b79da25df91e4575ae9。

## 2. 数学、数据顺序与参考隔离

以 \(\Pi\) 表示列置换，\(X\Pi=QR\)。希望 \(\Delta X=B\)，等价于
\(\Delta QR=B\Pi\)。令 \(\Delta=(QU)^\top\)，则
\(\Delta QR=U^\top R\)，所以必须解
\[
R^\top U=(B\Pi)^\top.
\]
源码 b[:,piv].T 的置换方向正确；r.T 为下三角，lower=True 也正确。若在精确实数下 Q 列正交且 R 可逆，此构造给最小 Frobenius 更新；当前执行的是 F64 近似算法，代码和协议没有把它冒称为新的严格实数解。

已独立读取 SciPy 1.15.3 官方 qr 与 solve_triangular 两个完整 API 页面。economic 模式及 pivoting 的形状/列置换语义、矩阵右端和 lower 三角约定均支持这条接线：
- https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.linalg.qr.html
- https://docs.scipy.org/doc/scipy-1.15.3/reference/generated/scipy.linalg.solve_triangular.html

X 按旧保护 32、teacher 12、已曝光新增保护 32 的顺序形成 128×76。B 是增量右端，只有列 32:44 填 D 转置，其他列零；最后须加父行 P，源码 absolute=parent+delta 正确。原 F32 bytes 用 little-endian 解码后升 F64 可精确表示；候选以绝对行而非增量 cast 为 384 个 little-endian F32 词。

参考虽在数值导入前读取并核身份，但其数据流只用于最终 384 词比较，不进入 X/B、QR、三角解、Delta、absolute 或 cast。不存在从参考填回不同词、按参考重试或据比较调参的路径。

相等只能继承此前实际建立、且输入与候选身份相同的存储合同。它不把浮点 proposal 变成严格实数解，不新增 teacher/native/EOS 或泛化保证。不同是有效的负观察，不应伪装资源故障。对角线比值和 F64 残差仅为诊断，没有被误当 condition number、严格 rank 或数值误差包围。

## 3. 作者在执行前发现并修复的 hex 输入问题

Root 发现固定 AFFINE_INPUT 中 wanted_delta_f64 是原规范十六进制字符串，而非 JSON float。V1 将其当数值会在科学导入前拒绝。此项是作者发现，本审阅不归功于独立 reviewer。

R1 限制 12×3 字符串形状、单 token 长度，逐项 float.fromhex，并要求 finite 和 value.hex()==token。它恢复原 F64 目标而非重新计算目标。已核精确差异：原源前 75 行及尾部 83 行不变，变化仅为这段解析。协议与 freeze 同步，原 data blob 和 reference blob 不变。此项已闭合。

## 4. 必修：fork 后异常必须收取已拥有 child

当前 outer 在 fork 返回 pid 后直接进入 wait4/文件扫描/sleep 循环，外围没有 try/finally。若 wait4、stat、sleep 或父线程中断抛异常，会跳过本任务 child 的清理和有界 reap；也没有 UNKNOWN receipt。正常 wall/file timeout 分支的 TERM→KILL→wait4 不能覆盖这些普通异常路径。

必要最小修补：

1. 记录 fork attempted、是否取得 pid、是否已 wait4 reaped；任何已拥有 pid 的路径统一进入 finally cleanup。
2. 未收终态时仅清理本任务 pid/group，并有界 wait4；killpg 的 ProcessLookupError 不足以证明 child 已退出，因为 fork 后存在 setsid 尚未建立组的窗口。可以对已拥有 pid 作直接 kill 的必要回退。
3. 未能确认终态时明确 UNKNOWN；完整 child CPU/RSS 必须 null，不把 0 或局部累计当完整成本，也不自动重试。
4. 已取得 wait4 的 usage 必须立即保存。后续 snapshot、freeze 读取、输出解析或 receipt 写入失败，不应让已观察的全 child 成本随未捕获异常丢失。失败也要保留结构化记录或有界 stdout fallback。

正常路径在 wait4 返回后补核 wall 上限是正确的；计时起点在 fork 前也正确。上述修补不改 QR 数学、候选数量或预算。

## 5. 必修：部分科学计数和有界读取

driver 的 counts 目前只在全部构造、比较及诊断成功后建立。如果 QR、solve 或 cast 返回前后失败，RESULTS 无法区分已经尝试/返回的科学步骤。应预挂计数，并在一次 QR、一次 triangular solve、一次构造 matmul、一次残差 matmul 和 384 词 cast 的调用前后更新 attempted/returned。普通失败保留部分计数；进程被杀而不能写回时应诚实保留未知，不要求增加科学调用来恢复记录。

outer 对 SOURCE_FREEZE 的两次 read_bytes，以及已 bounded 读取后再次对 RESULTS 的 read_bytes，没有读取上限。应使用明确 cap+1，或直接复用已经有界取得的 RESULTS bytes；不得以小型当前文件推定接口本身有界。该修补同时便于把 post-reap 读取错误放入上述失败回执。

## 6. 资源和费用限定

现有正常子路径设置一 CPU affinity、nice 至少 15、六个数值线程环境变量为 1、CPU 29/30 秒、AS 1 GiB、每文件 1 MiB。运行时记录实际线程数；环境变量不应升级成已测线程数结论。系统和库版本实际必须通过固定 gate，不安装或自动切换环境。

wait4 的 user/system/RSS 是完整已收取 direct child 的口径；parent observation wall 包含 fork/启动到终态观察的小开销，不应伪称仅 QR 算法耗时。child entry_cutoff 和 outer parent_cutoff 都明确早于最终序列化。单次 F64 候选构造与此前精确 Schur 的严格可达/dual/能量证明不是同一工作负载，不能将两者费用比命名为通用 solver 加速。

## 7. 审阅执行范围

本审阅为 0 数值执行、0 QR/SVD/triangular solve、0 cast、0 原数组/capsule 解码、0 模型/旧资格/云。未改作者源、未创建 commit 或更新 ref。后续只需审上述最小修订的确切源身份与差异，不扩大本次科学调用。
