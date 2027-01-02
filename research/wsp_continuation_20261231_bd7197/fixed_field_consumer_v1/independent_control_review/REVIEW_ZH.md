# 固定字段消费者：控制、资源和准入独审

## 结论

source tree 6b858c1481cd27520bc3060c6df3aa58f72cc387 的控制源码审查通过，可进入 Root 的真实源/输入物化与元数据步骤。本审不授予评分执行；实际 input freeze、runtime admission 和评分结果仍待取得。

完整读取 owner、worker、common、runtime_probe、stager、运行时辅助及输入读取器；29个清单叶子均逐字核验。一次纯stdlib源码ZIP检查核定26成员/25冻结项、全CRC/SHA和 S_IFREG|0600。目标AST/import/调用、私有数组和标签读取均0。科学语义采用已全文读取的HIA独审 tree4526d8423c7966d047c059f1a4f533f8caaf34e7，不冒充重复数值验证。

## 生命周期与外部边界

只有一次Popen；两deadline信号屏蔽覆盖spawn到PID/PGID/计数登记，worker安装handler/limit/timer后解除继承屏蔽。新PGID、WNOWAIT保留leader、先kill组再reap，以及异常清理都完整。

worker28秒协作截止，30秒是父进程观察实际退出的门。owner44秒成功门、48秒alarm，真实H外层50秒。RESOURCE旧键 owner_hard_seconds=48 是异常触发器，不是不可捕获的48秒退出；协议/README正确称alarm。必须另绑定真实外部硬限和owned-process回收。worker CPU20/22、AS512MiB；owner CPU10/12、AS256MiB；H1CPU/物理768MiB。虚拟AS与物理cgroup内存分列，当前没有实际资源观测。

回收后核两日志各1MiB；行64KiB、文件4MiB；逐行fsync后才计完成。最终总量8MiB/256文件检查包含新manifest/terminal。首manifest准确说明它不含自身及后来terminal。最终检查/时间失败或外部非零，均否决先前成功文本；失败须收整个原输出目录，不只RESULT。

## 准入和运行时

stager只复制固定源和六份原件；恢复RESULT/外层观察用完整descriptor及Root最终review绑定。补充树314ccabb55fdee966e8ed53180fda6958e7c4a83是描述元数据；我未代读实际字段和原回执，不能替Root填写外层成功。代码实际入口read_config，补充文字load_config是无执行效力的名称笔误。

恢复外层的direct-bounded schema没有被错误当作H schema。旧文件失存历史不变。runtime_probe要求原CPython3.12.3、名义/真实解释器分列、启动/导入路径、NumPy2.3.5及原运行库文件。worker核实际NumPy模块来源/build config并前后复核；不扩大为完整OS/FENV。原3503库文件此次实际通过仍待metadata。

前后hash不是敌对并发替换的原子防护，SourceOnly不是OS沙箱；此包覆盖固定受信任任务的有限执行。

## 结果口径

384仍为TRAIN，各354保护/30剩余；64旧流已暴露且每族16独立pair。TRAIN混合JSON标签词法先读已明记。预测全部seal后才语义评价，无字段/tau选择反馈。所有位差、负结果、保护动作失败均保留。708动作诊断不等于完整margin/RMS重验，原score没有概率化，不给Brier/NLL、ACT、金融或NDU结论；mixed-sign不冒BP。

最终Root仍须绑定实际六输入、metadata外部0、运行库、两份独审、真实恢复成功及唯一请求。有效完成须worker0、owner0、外部0与完整输出身份合取。当前科学与quality/production adoption均false。
