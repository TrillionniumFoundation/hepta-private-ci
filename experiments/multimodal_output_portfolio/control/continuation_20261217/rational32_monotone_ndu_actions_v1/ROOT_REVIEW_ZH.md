# ROOT全量审阅：Rational32整包工程门

本门固定产品source 230a08cd239560cfb8340f0e3c2912bb8752e0aa、tree3d38f24f7ee38a79e86665a36e1d6890e72959b0，直接父/format/history base均b6178b6a7310b0b705a25d91adfe8a95ff7c997c。工程事件使用另一次正常push；它不是科学试验，不改变任何模型或生产权限。

## 完整源码与差异

ROOT完整阅读447行helper、202行workflow、完整合同及资源表。相对实际194测试通过的旧Signed32门，helper21组与workflow8组literal替换逐个核次数，正向恢复完整新字节、逆向恢复完整旧字节；RUN全部16个变化字段亦正逆全字一致。没有遗漏源码执行分支、削弱protected_lines或换日志算法。完整delta和原来源保留。

原78针中76针全字身份保持；变化是lib与已应用的旧Signed32测试纯格式后像，另加Rational32 core/tests两源，故共80针、1177055B。ROOT对这四个变动pin逐字核其已读源的bytes/SHA，作者则在230a完整重新读取全部80件、11目录树462条entry。该读取范围不扩称整个workspace所有传递依赖语义审计。实际source diff由ROOT提交，只有三个Rust路径，另外13为文档/原件。

## 测试及后处理

完整codex-hepta-ndu crate不加filter；旧55个required原顺序保留，新10个与实际Rational32源码声明全同，合65。总测试数量尚为null，不能把旧194或预计数量称为新通过。流程严格test→fix→fmt；test源必须不变，后续只准三Rust路径且cfg/权限行不变，最终完整patch待另审。postprocessed_content_tested=false保持。

所有80源及engineering原件、50命令型阶段记录、五快照、原JUnit及失败前缀由原正常载体保留。动作源码仍绑定原固定action commits；正常push/run_attempt1，独立并发组不取消其它任务，也不循环重跑。

## 资源与原件

保持job45min、gate36min、command deadline2040s，test1200/fix600/fmt120、final capture90s。单构建/测试线程不冒称cgroup硬CPU/内存限制；8GiB free只是观察。每快照160路径/8MiB单文件/64MiB合计门保留，不冒称总artifact硬上限。

五关键原件raw6MiB、8192-byte chunks、encoded12MiB、index256KiB完整传输门原样。normal log完整性与gate_passed分别检查，test/fix/fmt局部成功不能覆盖原件缺失或身份失败。

ROOT60项静态/原字检查已完成，无本范围阻断；本次发布允许原门正常执行。尚未运行新Rust、AST、编译、fmt或模型，实际成功/失败以新job原件为准。另一个代理的附加独立审阅尚在进行，完成后按原字附入，不代替本次ROOT审阅或真实工程结果。
