# NDU u512 完整源码与控制链独审

结论：源设计通过，可进入独立 metadata；科学执行许可仍为 false。绑定 SOURCE_FREEZE.json 3905 B / a12ee3da43320a65dd9ab8c17d24fde82bdb9c99f4c1e6b30472adb5c84cb407，源树 b404fa9881d32b429bf783a1bf5035f8a8ca607a。19 项正文逐原字核对，合计462604 B。整数/参考/符号证明的详细审查附后。

## 标准 SDK 与病例

原16输入不变。未来16次encoder尝试、9packet、7宿主拒绝；9Core病例为7算术完成、2κ拒绝。原Session以同一emitted artifact作baseline/candidate。固定329f service先各做一次9病例reference，再各做一次9病例native normal batch，共18VM和18native；warmup0/repetitions1、无trap额外批次。emit和encoding重编译各一次，共2目标编译/链接。artifact_bytes objective接受unchanged，不将延迟噪声称改进。

本审读了原Session、service _compile/_hia_evaluate和runner的对应路径。没有adopt/acquire/invoke_lease/release，也不打开旧store。真实资格还须官方parse/verify/emit/encoding和实际报告，不能由静态审查冒充。

## 读取闭包

292299B Core沿正式source.kind=path捕获，工作负载亦为path。新artifact_root只准NDU.core.json和NDU.WORKLOAD.json两叶，SDK原capture_path/profile不改。NDUOpenGuard只覆盖init_artifact_path_guard，audit直接继承原BoundOpenGuard，sys._getframe(1)仍面对真实caller。CodeType/module/namespace、parentfd、祖先、flags、limit和leaf identity全部保留，无跨帧搜索或相对通配。

实际八selector必须None，native helper selector为空；不清空环境变量，不改变installed profile，也不转owned/hosted入口。原492源码、198已含资源和426B marker保持；92runtime keys与GNUld另核。92keys不是完整stdlib/loader/机器镜像。

Stage核ZIP regular0600/CRC/SHA/完整集合并做AST后才create-only。Metadata仅核闭包与Python AST，不导入SDK或病例，不做Core解析。独立metadata终态与Root真admission是后续门。读取旧runtime binding只为环境键，不消费其旧张量。

## 计账和保存

guard两次Python compile只构造原loader/capture的code-shape；与2次目标编译分开。SDK constructor内部discovery parse/verify/assembly不是零。协议RNG0按科学采样解释，UUID/临时名/解释器熵未仪器化，不扩大成所有随机源零。

Profile先按event/co_name过滤，再核固定源码路径。entry、return、真实measured/completed计数和全部36次role/case观测共同验收。失败journal和active frame保留未确认工作，缺观察不填0。

保存完整704B独立期望，实际VM/native比length/SHA/status。该evaluate路径不回收actual native buffer bytes，期望不能冒充实际原字。真实ELF由原Session分页读取并整SHA核，measurements/cost ledger和关闭后的新SQL/artifacts保存。

## 资源和清理

120s成功、124s绝对清理、provider125s。owner CPU soft5/hard121，worker soft100/hard121；任务cgroup核1CPU、MemoryMax<=1GiB、nice>=15，与worker4GiB虚拟AS区分。预算不因异常重新开始。

Boundary先持引用后初始化，service先持引用再构造，失败可清理部分句柄。唯一Popen在信号屏蔽窗口注册，PDEATHSIG、WNOWAIT保留leader，单次PGID kill后reap。最终日志64KiB门已核；manifest和terminal计入最终4096文件、8MiB单件、64MiB总量门，均须在120s成功期限内。

源/输入/runtime/生成artifact在close之后重核，guard拒绝须0。若文件写completed之后晚检查导致实际exit1，组合结论仍失败。CPU/墙钟前缀起点不同，不相加作虚构完整费用。无自动重试或UNKNOWN retirement。

## 尚未发生的工作

本审无H进程、task import、Python AST/compile、Hepta parser/verifier、病例构造、Fraction参考、SDK、VM、native或模型执行；只读Git原字和JSON结构。未变更source、refs或生产权限。

Root须取得authoritative stage和metadata exit0，绑定实际结果/terminal/review/freeze，再写新config与true admission并唯一派发。整数结果不能建立真实epsilon/eta、共同方差、收益law或自适应选择前提，不改变stage/CAS/AlwaysRestore与生产接受权。
