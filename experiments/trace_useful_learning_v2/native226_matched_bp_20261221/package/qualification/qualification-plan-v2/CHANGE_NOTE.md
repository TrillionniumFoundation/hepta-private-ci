# Q runner V2：只修 create-only 异常落盘边界

V1 原字保持。新增 run_created_here=False，仅 RUN.mkdir() 成功后置 True；异常日志只由创建该 RUN 的当前调用写入。既有 RUN 的失败预检不会给旧目录追加 LAUNCHER_ERROR。ACTIVE_PROC 回收语义不变。科学输出仍为首次 qualification-q-v1；无数值、样本、容差、计数、资源、ELF 或运行库变化。只做 AST 解析，0 Q/T。
