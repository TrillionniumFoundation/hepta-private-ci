# E96 driver 独立静态审阅

## 结论与固定范围

绑定已发布 driver commit 8b90aaf74189fd984b40d1b2180ca60c366df0bf，SOURCE_MANIFEST 1624 B / 1e184896c4e02c7eada382282df1ca3bc316804b43bf024dba23fded7cf4d3fb。13 payload 全读，其中七 Python 共925行。另读四核心、原 model/pinned_inputs/reference_graph/forward_ledger/fit_reference/bridge_io，以及固定 NumPy format 两文件；共26件含 driver manifest，首末完整文本和SHA全部相等。

发现两项可定位的失败路径合同问题，已同时发给作者和 Root。它们没有产生“此固定真实输入已失败”的观察；本次没有导入、AST、NPZ/gzip解码、模型、梯度、LP、资格、Native、HIA、Git或事务执行。当前不能把此静审写为整体运行通过。

## F1：gzip 返回字节门允许失败前多返回整行

位置：driver_review_v1/e96_input_io.py，Lines.next 的133–136行；finish 的144–146行。
next 始终调用 readline(131073)，返回之后才检查累计 self.bytes<=self.cap，未用剩余额度限制请求。若前面已返回 cap 字节且尚未到 expected 行，下一调用仍可返回最多131073字节才拒绝。即使此前小于cap，最后一步也可越过cap至整行级别。finish 另有一个用于证明EOF的read(1)。
因此 DRIVER_ZH.md 第3节及 BUDGET_PROPOSAL 所说“返回解压字节上限”在失败路径不是读取前硬上限。源码确实拒绝该流，不能误写为坏流被接受；问题是声明的资源边界与实际可返回字节不一致。

最小修订方向：next 按剩余许可字节缩小读取，余额耗尽且还需行时先拒绝；如保留超限探针，必须只给明确的单字节探针并在计数和协议中单列。EOF探针也应同口径。保持原数据cap，不以扩大cap或删除负例消除此问题。有限资格可直接覆盖“恰到cap但仍需下一行”和“尾部额外1字节”，不用模型或旧数据重算。

## F2：关闭错误可覆盖原始读取错误并漏记计时

位置：e96_input_io.py，ReadSet.read 的94–100行。
读取或身份校验先报错时，except 已把原异常写入event并重新抛出；finally 中的 os.close(fd) 没有独立捕获。如果close又报错，传到driver的异常变成close错误，原 event 的wall/cpu更新也被跳过。原始错误仍在event或异常链中，不能说证据完全丢失；但外层 failure 指向的是收尾错误，并非最早读取错误。

最小修订方向：显式保留primary，close错误另列；close失败没有既有primary时才作为主错。用嵌套finally确保wall/cpu总能更新。不重试该输入、不把关闭尝试写成关闭成功。失败路径的有限模拟即可覆盖“read失败且close失败”，无需新科学。

## 旧切片、hidden 与 W 接线

e96_model_inputs.admitted_model 保留原 JointLowCost 构造和完整 STEP600 参数字节检查；buffer 元数据与 model_identity 对应，21-role整体身份再等于保存COST的 original_identity。STEP600完整文件pin和原64 bias hex也分别相等。新W来自这个实际model的 image_refiner__2__weight，形状64×32、原冻结状态和实际字节SHA均记录，未以旧cost向量相等代替W绑定。
e96_reference 的两块顺序固定为 output bias64、hidden bias32；只打开这两块requires_grad。在同一原图上作三次autograd.grad，不detach image_i→post-I actor 或 IT文本链；仍是连续参考图，不称整数q+导数。
HiddenLedger 只在第8个dense调用 image_refiner.2、输入[1,10,32]处保存真实原图输入，核该输入SHA。Replay再要求hidden的10×32原字节SHA等于旧trace第8调用input SHA。
Replay对每行3个moment、192个旧梯度字及1280个叶字做C-order字节相等，保留±0差别；同时核ID顺序、旧64 hex、完整15调用的结构/输入输出SHA。是否在新增reverse目标后仍逐字重现，必须由未来真实执行决定；静态结构不保证实际重放成功。

## 输入限制和输出范围

33个唯一固定文件由INPUT_PLAN冻结，声明首轮26296177 B，成功前后两遍66次/52592354 B。失败读取也登记一次机会。ReadSet基于实际os.read返回量计费；无重复失败重读。
13个NPZ在任何数组分配前先核唯一平面.npy成员、成员数、加密/压缩方式、每包/成员16MiB声明界，NPY头最多10000B、维数≤8、无object及精确payload字节方程。随后np.load消费同一已SHA验证的内存字节，allow_pickle=False；所用NumPy read_magic/header API的长度前缀和游标语义与实际固定源码一致。累计声明界64MiB在np.load前核验。没有发现该头部读取接口的确定格式矛盾。
gzip行/总量/EOF检查能拒绝坏流，真实失败边界须按F1修正。完整成功要求9流恰好各512/5120/512行并EOF、所有13个NPZ完成；未解码真实旧数组来声称这些条件已经成立。
e96_io按实际写入计数，184MiB writer cap给最终owner的192MiB总门留8MiB；单文件64MiB、raw trace32MiB、数组16MiB、单JSON16MiB。close/fsync/写失败锁存在errors，最终passed不能忽略它。此薄层不替代尚待冻结owner的最终库存/实际总字节门。

## 工作与恢复

Work.reserve在每张新图前登记固定seed/row顺序；最多1536图，逐图15次dense、646432 forward MAC，完整23040次dense/992919552 MAC，4608次reverse。 attempted、operation_returned、validated分开记录；反向MAC保持unknown，原上游4608次另列。
每行数值返回后先留数组和returned标志，再做旧字值/精确聚合/cost检查；失败保持partial，不把已经返回误写为已qualified。trace写失败保留原attempt错误，后续记录evidence_failure。
fit的finally逐参数恢复requires_grad，核.grad为空、21角色字节未变及linear绑定恢复，关闭所有输入/输出流；失败时只在剩余输出和期限允许时保存partial，不补算。driver再核三模型清理、四类训练数组身份、CPU RNG、读取首末SHA及全部计数。科学/最终化分别1100/1160s，且调用外层checkpoint；真实owner的更外层期限与H终态仍须独立闭合。
新32维根梯度使用 -Σdm/(5Σm)，quality和negative pixel取均值；保存dual的投影只检查这一dual，all_old_optimal_duals_tested及positive_reference_gain_proved明确为false。原五门、真实候选和端点评价都未运行。

## 后续审阅边界

四核心已由作者/Root等先审；本轮为driver接口交叉核验，并未执行其完整算术计数。有限资格和独立owner尚未给出最终冻结路径，本报告不替它们背书。请保留当前v1字节；若作者修F1/F2，需独立新revision及最小差分，再补窄静核。
