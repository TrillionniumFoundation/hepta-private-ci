# Startup V2执行载荷
build_payload.py只读取固定12600B观察器，核SHA、AST后生成内嵌原字节的payload，不在构建机运行候选。
payload核解码原字节、独占写源并读回，保存发布身份与源SHA，再以同PID exec进入/usr/bin/python3 -I -B。观察器自己再exec至新空pycache前缀，全部保持官方受管进程组。
完整payload SHA/大小及源literal须在正常create前审定，源码/构建器先发布并逐字回读。publication是外部实际发布身份记录，不独自证明Git内容。
唯一新任务采用原账号T4 STANDARD与research-3600s-128m-v1；submit明确--wall-seconds 60，候选内部35s。官方只读select先观察可用性。
三个artifact为startup_roles.json、startup_summary.json、startup_source_identity.json；原stdout/stderr与真实provider exit另取。候选初始启动失败可能缺件，不伪造补齐或自动新key重试。
完成或失败后按原job/provision身份取回并正常release。source_receipt不声称候选已成功，观察器自身也不授予原生产来源准入。
