# H3 正常库存观察：来源检查通过，T4 当前可用

本轮已完成一个固定账户上的单次原始 inventory 观察：正式来源与认证门保持原样，控制器和原 inventory 均为 exit 0。安全投影显示账户已授权、活动运行时数为 0、T4 standard eligible 为 true。此次没有计划、分配、模型、训练、编辑器或参数修改。

这是一份新的瞬时可用性证据。它没有进入 Router.plan 的请求锁，也没有建立资源预留；不能据此改写前两次 BOOTSTRAP_OPERATION_FAILED，更不能把那两次失败解释为已确定的认证问题。下一步仍必须由正式 plan 自己重新观察并通过原门。

## 实际条件链

原 v1r2 暂存因祖先目录权限为 0775 而被严格门拒绝，控制器 exit 1，尚未创建目标目录。随后只读元数据确认了该原因。v1r3 改为已经核实安全的 home 直接子目录，四份诊断代码、SDK、原 launcher/manager 和所有权限门均未修改，也没有 chmod 既有目录。

v1r3 暂存 exit 0；5 件、39,076 字节完整原字读回。唯一资格调用 exit 0，8 项全部通过，失败和错误均为 0，源码前后相同。之后才派发唯一 inventory 观察。其 12,333 字节安全观察与 1,472 字节 RESULT 已完整取回，并与控制器 stdout 的 SHA、大小逐项闭合。

固定 trace 共 136 个事件，11 个选中 frame，0 丢弃、0 callback failure。可见原 Backend 构造、inventory、assignments、read_rest 和 close 均正常经过；三个异常事件都是正常结束链上的 SystemExit，实际退出码为 0。trace 不读取局部变量、异常内容或返回值，不持久化原 SDK 或正常命令 stdout/stderr 原文。

## 成本与界限

唯一纯函数资格记录 CPU 0.000999390 秒，fsync 前墙钟 0.000542008 秒。观察 driver 记录 CPU 0.080119666 秒、finalization 前墙钟 8.420055843 秒；child 记录 CPU 0.932677748 秒、结果生成前墙钟 8.204601506 秒；父进程观测 child 生命周期为 8.336687848 秒。这几个墙钟区间重叠，不能相加。它们也不是 GPU 活跃时间。

原两次计划前失败、v1r2 暂存失败及此次读取、资格、观察都保留在累计研究成本中。归档本地验收曾把实际 FREEZE.private.json 路径误写为 FREEZE.json，原 FileNotFoundError 与工具响应已保留；修正只读取已经保存的原件，没有重复资格或 inventory。

H3 科学调用仍为 0。原 H2 科学成功、部分证据已取回但完整收集失败的状态不变；不以本次 inventory 抹掉 H2 成本，也不把 H2 标成完整 COLLECTED 或质量已核验。

## 后继范围

若继续，候选步骤是同业务、同已固定账户的一次正常 inspect；仅在实际 REQUEST_NOT_FOUND 时，才用完全相同的 H3 source、T4、600 秒、单一完整归档声明和所有数值环境门准备正常 plan。仅 controller 管理 key 需要新身份，以保留前次权威失败；不会重放旧 controller。实际 PLANNED 正文仍需独立核对后才可能执行模型。

本包的字段、原件身份和精确成本见 [ACTUAL_PUBLIC_PROJECTION.json](ACTUAL_PUBLIC_PROJECTION.json)。完整原控制请求、来源路径和安全观察原件保留在私有证据中。installed_source_registry_auth_or_lease_modified=false 只描述本诊断没有修改这些对象，并不承诺正常 SDK 缓存或刷新行为完全没有写入。
