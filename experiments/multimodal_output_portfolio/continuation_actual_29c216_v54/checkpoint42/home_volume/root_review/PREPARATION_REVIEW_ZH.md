# Home-only 准备阶段根审

本记录绑定完整源 MF `3e1b9d6a1e04d6ee8dcd72ab1a7987330feb2d93f27dd3274de49469cbc13707`。完整619成员/206 AST、全部563父件原字、26变更件及五个安装请求已经核对，实际五阶段安装的normal/start/终态、全部日志及磁盘结果均通过独立读回。

根全文读过新 installer、COPY_LEGACY、meta_io、source/storage_contract、source/storage_snapshot、jw_resources、run_once、saved/jwr_storage、jwr_contract、MAKE_METADATA、OBSERVE_CURRENT，以及全部六份布局/资源文稿；saved/run_saved只有一处提示文字变化，完整差分已读。source/controls两份snapshot和三份storage_contract应保持同字，剩余科学依赖按完整父件身份承接。此记录仅授权新的 COPY_LEGACY 和 OBSERVE_CURRENT 元数据步骤，不填 producer 的11个科学授权旗标。

COPY使用固定旧9e完整505 donor；在新目标创建前全量核字节和namespace，创建只用O_EXCL；每文件fsync和全读回后对有限新目录逐项关闭。保留180+60/240秒预算及失败前缀。原984a复制失败已另由独立恢复作业闭合其505源码缺件，但本任务仍按冻结合同从9e donor作新副本，不把旧失败改写为成功。

observer只读取原解释器、NumPy、core、native正文和实际CPU/内存/目录容量；不调用native或模型。两目录必须同dev、不同inode，容量取两个样本的min；要求125GiB与1000016空闲inode，不相加重复容量。物理块峰值仍是未证明量，条件性尾块规划不冒称实测或独占存储。

两个正式 normal 中的所有路径、source SHA、key、资源和环境原字已读。新source安装成功不会代替复制或资源观察的实际成功，二者通过后继续形成可审的 producer draft。
