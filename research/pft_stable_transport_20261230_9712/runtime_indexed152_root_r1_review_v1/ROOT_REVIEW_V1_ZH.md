# Indexed152 R1：名单修复与新一次联合验证

原 run 53157088861 的失败保留。原接口 8 组通过，模型环境六阶段成功；首次 Session.open 在 INDEX_CLOSURE_ROSTER 拒绝，尚无模型初始化、checkpoint 解码或 native query。原任务不是 UNKNOWN，也未重新运行。

Root 从已发布的原 V1 逐字核对新源，共 405 项字节与差分检查通过：provider 的 381 个冻结文件中 375 件原字节保持；Actions 的 12 件中 9 件保持。唯一模型路径逻辑修改是接纳原包中的 337 个平面 Python 文件和两个精确命名的 HIA 资源。全部 339 个原文件的 SHA、目录集合、拥有者、权限、已加载模块来源及 runner 身份检查保持。旧 README 的“339 个 .py”计数错误以此纠正。

Root 已完整阅读新名单段、实际三份可执行差分、8 例回归脚本、Actions 总差分和完整 workflow。独立审阅者另外全文阅读新 provider 模块与差分，未发现必须修改项。8 个固定名单表达式用例实际全部通过；它只执行冻结源中的三条名单语句，没有实例化 HeptaClosure、导入 helper 或执行模型/ELF，不等同于文件系统或联合模型验证。

修复源已发布 59c4118e32e0733d080a1e065926518fd9cc4fe8。新命名空间为 pft971240-runtime-indexed152-actions-v1r1。下一个提交只通过新的 ADMISSION.json 触发一次 workflow，绑定该 fresh parent；保留原 run、旧 admission 和原源。没有 schedule 或自动 retry。

执行合同保持原固定模型、输入、权重、ELF、39 wheels、44 个供应对象、306218450 B 和全部资源门。新的接口结果须独立通过、封存和上传，才进入模型组合。完整正面要求 152 次 forward、2032 positions、88 次 native query，以及原 teacher margin、64 项完整词表保护、递归和恢复门。技术完成与方法通过分列，负结果保留。

目前本准入记录没有新联合模型结果。实际原始日志、完整 payload、成本与终态将在唯一新 run 中记录；原 runner 不提供的逐次 native 原流和 CPU/RSS 仍保持 null。用户已经授权继续研究、实验及推送，本次新试验是针对已定位错误的必要验证。
