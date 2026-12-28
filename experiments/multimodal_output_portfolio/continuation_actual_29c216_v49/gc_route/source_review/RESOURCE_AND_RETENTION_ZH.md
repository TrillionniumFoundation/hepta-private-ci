# 固定有限资源与完整保全

## 1. 实际调用矩阵

一行原输入、三条路线。21 个旧图仅字节/图读取；1 次 packet admission 包含 4 次真实 decode。三个 compose 各含 4 serialize、4 decode、4 visible check。新原 Recorder 总 44 calls / 88 request-return captures，加 12 个显式完整 snapshot，总 100 typed captures。12 个实际 payload 各保存独立全字文件，同时在完整返回图中引用。

4 个 log-law：action5 + text94×3 = 287 exp intervals / 574 exp points，4 log intervals / 8 log points / 4 ln2。1 个 q/p event law 无 exp。8 个 draw 使用 128 个**固定 caller bytes**，没有系统 RNG。成功 sampler journal 608 项：574 exp、8 normalizer、8 log-prepare、2 event-prepare、16 draw。累计 ops≤400000；原每 law≤100000、整数/有理位数门和项数全部原字不变。

这些是完整返回边界计数，不伪称每一个整数运算单独 fsync。每次 codec return 与每次 law primitive 完整 trace 在 ACK 之前按全字保全。source-only 作者没有执行任何函数验证这个矩阵。

## 2. 有界存储和内存

消费原文件通过原 Files/read/token/ZIP 机制。所选原件复制总额≤96 MiB。每原 graph≤20000 nodes、8 parts、2 MiB节点字与1 MiB array/bytes pool；继承 GraphView 的原格式门不改，允许的两种 state 只惯性解码成带类型标签的 dict。

新 typed capture 只支持原 codec 的 Memory/ObservedPacket 两真实类，以及 dict/list/tuple、完整 F64 arrays、bytes、scalar/Fraction。不恢复旧类；不凭单次原样本没有 alias 推断所有输入没有 alias。每次图以对象 identity 编码 DAG，拒绝 cycles；保全后针对仍存的实际值逐类型、顺序、全部 raw words 和 alias 双向核对，再 ACK。长 Python 整数 tuple 以完整有符号64位词表示，长度/类型/逐元素回读；不是截断或改成 NumPy 原类型。

每新 capture≤8192 nodes、depth48、节点字≤2 MiB、完整 pool≤16 MiB；最多128 captures；全 typed 原件/CAS≤64 MiB。每 CAS dedup 都比较全字而非只相信哈希。最终逐文件重新全 SHA/EOF，原件完整进入 STORED ZIP。

sampler 每 exp request/return≤10 KiB，其余≤512 KiB；574×10KiB+(8+8+2+16)×512KiB<24 MiB。因此 journal24MiB门不依赖压缩。128 capture门是失败前缀的有限上界，成功仍必须恰100；完整 file count<4096。所有数据合计≤192MiB，ZIP_STORED≤208MiB。源≤8MiB、96payload、64Py。每个门真实失败，不截断、删字段或暗中复用旧成功 ACK。

峰值：继承原 metadata/INDEX/report 加一组原 graph offsets/两fragment cache（各≤4MiB节点+16MiB池）、32MiB原CAS缓存；21选定图逐个读，只九节点数组需保留（逻辑 array原字<9×1MiB）。新 typed encoder单图的16MiB池、2MiB节点与少量alias表；law对象/trace≤24MiB。旧原ZIP整档不读入内存。这里给构造性有限项，不把 Python对象理论小计冒称实测RSS；AS1.5GiB硬门和独立root现场资源是最终准入。

## 3. 时间和失败语义

入口开始计时。work600s、close最多120s，绝对 D=min(entry+720,开始close+120)；normal780s、1CPU、2GiB cgroup。CPU软480/硬600s，AS1536MiB，单文件208MiB。执行前free≥512MiB，足以容纳192MiB目录+208MiB档加余量；原source/输入存储在外，不能当本次免费 I/O。

工作 alarm 和 SIGXCPU 先武装同一不可捕获 closing timer，再抛退出工作流；任何清理/ZIP implicit close 都在 D 内。deadline直接 os._exit(124)，receipt/stdout flush后直接 os._exit，绝不提前关 timer。CPU硬终止、存储满或绝对D只保证已durable前缀；不保证完整receipt/ZIP。

CPU、墙时、磁盘I/O字节分列。600s是预算不是完成预测；不从此前wall−CPU断言某唯一性能原因。全部失败前缀保留，禁止自动重跑。

## 4. 当前环境与来源门

使用已存在 V4 shared venv 的 Python3.12，但不把 V4 preparation 的整个目录 inode/mtime清单要求为此无模型codec调用的数学前提。根必须独立当前环境观察：准确选中的解释器路径、resolved binary完整SHA、实际版本和NumPy路径/版本；before/after匹配这个新原件。旧wheel cache删除不由本包泛化放松旧 F/R 门；旧58b6和V5 source全字仍按原准入器核验。

原 point已经正确的实际 normal/root admission 是来源证据，不是新源授权。新 root review 的六项必须根填写；builder全false；global_first_run_assertion恒null。这里只新的有限功能研究，不依赖无法证明全host全局不存在的断言。
