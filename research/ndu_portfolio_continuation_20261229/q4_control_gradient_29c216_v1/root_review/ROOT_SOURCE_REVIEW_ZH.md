# Q4 root 源码审阅与首次执行准入

## 结论

准入 MF `687da1ee13f86a1fb9ba6bdadfd80cd4eb3bba846ac6eb35309164c667492504` 的有界首次 producer 执行。准入仅涉及本地合成有限图，不预填数学通过、梯度正确或训练收益。

原 source 的 47 个文件与完整 ZIP 已逐字、SHA256、CRC 核对，23 个 Python 文件仅进行 AST 解析后复制到独立 create-only source_verified。源代码没有在复制阶段导入。完整安装报告为 ROOT_SOURCE_INSTALL.json。

## 数学审阅范围

已读物理原件及父接口、固定 13 点输入、完整控制表、两种导数与其独立保存读取器、费用分解、残差界、16 项变异注册及 proof。原点、概率与 exposure 的三个共享参数方向保留 total primitive JVP；reverse 不重复沿 physical parent 计入。own 值表使用自身 child；optimal 展示提示产生的策略另行完整求值。随机 post fee 留在 Gplus 内；Reset 不消耗 Flow 折扣。

两套导数分别采用 moment JVP 和 q/psi reverse。独立平方见证读取器不能导入构图器、生产求解器或根构造器。已核读者 13 模块的闭包。最终 suite/read_suite 与此前已读版本仅末尾空行不同。

## 生命周期审阅

L01 非退款写前预留、L02 typed JSON 来源比对、L03 同一时钟的不可延长关闭已经逐字审阅；独立 runtime 同行再次核对唯一 manifest、profile、47 件 namespace 与三项修订。

实际 shell 从模板 argv 填入真实 review SHA 后经 shlex.join 重建。未派发模板中的带引号占位符不能通过简单字符串替换照搬；真实十六进制参数的 canonical 字符串须与 saved verifier 完全相同。所有其余参数和资源额度保持已审合同。

每进程 120 秒 work、60 秒 close、180 秒内部绝对时限；CPU 90/120 秒、AS 768 MiB、单文件 32 MiB、总输出非退款 512 MiB、最多 256 名称预留、单 CPU、nice 至少 15。外部 210 秒 timeout，TERM 后 5 秒 KILL。这些额度不证明必然完成。

## 结果准入条件

producer 实际 exit0、完整 stdout/stderr 和 exec/poll 原封套、117 件完整产物、source 前后关系相符后，才产生 reader 的独立真实 review。reader 独立执行并核全图、全表、平方见证及所有非 no-op 变异；root 还须逐例检查拒绝 code/path 是否对应注册修改。超帽、缺件或数学拒绝保留完整前缀，不删案例、扩大额度或冒用先前实际。

原始有限差分无本包内截断余项界，其与梯度区间相交/不相交均只是诊断。位移 ACCEPT 不等于执行了优化器。真实媒体、encoder 充分性、共享最优 actor 与 foundation 训练仍为单独工作。

