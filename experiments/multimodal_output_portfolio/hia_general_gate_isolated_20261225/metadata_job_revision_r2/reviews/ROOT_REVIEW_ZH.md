# HIA 元数据 r2 根复核

根已全文读取 runtime_job_identity、固定16项mapping入口、capture_environment、admission、run_qualification 与实际 execute_once，对照已读取的官方 hepta-runtime@4e0225 job注入/原生ID格式。只保留原 HEPTA_RUNTIME_JOB_ID，其他 HEPTA_* 名称在读取值前拒绝。历史capture与当前qualification各自保持ID，不要求两次作业ID相同，不把ID当授权令牌。

原字比较确认14旧文件（含两overlay、整数参考、风险HIA、native/proof矩阵）不变；七个协议资源/数学/权限节对象相等。新mapping计划4接受/12拒绝、16次合成ID读取，0真实环境值/Hepta/Z3/SMT/native。每项返回先写再断言。

旧metadata exit1及完整原件保留。r2尚未运行；实际环境锁、efc259 checkout与Z3依赖仍需正常独立准备。PREPARE_SOURCE_ONLY仅按固定packet/manifest物化27文件及AST/compile。根复核同意进入已发布源的静态准备及纯mapping首次运行；1152 native/35义务结果尚未产生。
