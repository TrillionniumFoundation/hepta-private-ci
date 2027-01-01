# Pocket4 已知工件与训练进度：一次当前性只读方案

这是新的、明确时间戳的 metadata/currentness 事件，尚未执行。它不重做此前内存守卫、被拒绝的六次前向或19:52的旧观测。旧观测原件 SHA 和六个实际路径绑定在协议中；旧源码缺失的事实不因本方案改变。

## 可以回答的问题

固定已知候选目录内的219,353字节 candidate 与9,988字节 adapter 是否仍为原 SHA；controller 记录的 latest ID 是否仍指向它；controller 的 ADMITTED/RUNNING/COMPLETED/FAILED 与 HOLD 状态是否变化；原 input controller 的报价／失败计数是否变化。若 controller 指向新 ID，仅报告与已读目录不一致，不展开新路径、重新寻找大模型或称已检查新候选。

读取5个固定文件：control≤128KiB、input≤16KiB、candidate≤256KiB、base manifest≤4KiB、adapter≤16KiB，共≤430,080字节。第6个路径 model.safetensors 只 O_PATH/fstat，0内容、0新基座hash。5个读文件每个完整SHA并保存前后fd属性；不输出adapter字节、完整candidate JSON、账户或凭据。

## 隐私和状态边界

父目录逐级fd-relative O_PATH/NOFOLLOW，正文以O_RDONLY/NOATIME/NOFOLLOW读取。NOATIME权限失败即失败，无降级。只接受当前uid1000的普通单链接文件、拒绝world-write；对既有文件不将group-write误当私密科学输入违规，也不改变权限。只投影显式字段与有限整数／布尔／64位hex身份／96字内大写原因码，其余内容不导出。

无systemctl、无/proc、无服务或broker socket、无配置／环境／OMS／HFX／journal扩读、无Torch、无GPU／lease／训练动作。已保存的controller数字只说明控制记录，不证明所有可能进程状态；各文件逐次读取并非原子快照。原默认collector未来计数也不覆盖他方已保存WATCH226评价证据。

## 成本与失败

一个stdlib Python：CPU soft3/hard4秒，AS128MiB，32fd，5秒alarm；H请求1CPU/128MiB/8秒、nice15，不把请求的cgroup属性预称已生效。正文≤430080B、总stdout≤32KiB。完整START、结果和TERMINAL后再次检查时间/CPU；真实H durable exit和全日志才是整体终态。内部CPU计时不含解释器早期导入或最终teardown，CPU硬限覆盖进程。

数据稳定性／格式／权限等失败保留局部读数和整体FAIL；不是生产配置错误。UNKNOWN仅同identity恢复，不新key重读。源码只通过AST和人工静审，未导入或执行。下一步由root对源和协议快审后机械冻结一次。
