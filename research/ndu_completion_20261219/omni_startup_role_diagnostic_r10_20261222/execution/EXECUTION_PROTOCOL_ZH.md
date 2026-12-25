# Startup V3 载荷构建与后继执行
当前 SOURCE ONLY；未运行 build_payload.py、观察器或任何 provider。
构建器从 V2 原件机械替换固定 source bytes/SHA 与 source_v3 文件名；算法/同 PID exec/三个 artifact 结构不变。
build_payload.py 在将来只读取已发布固定观察器，核长度/SHA/AST后生成内嵌原字节 payload，不导入或执行观察器。
payload 的内嵌 source SHA、长度、全部字节、发布身份和模板反构必须核对；publication 字符串自身不等于 Git 内容已验证。
provider 独占写 startup_role_source_v3.py 并读回，先写 startup_source_identity.json，再同 PID exec /usr/bin/python3 -I -B。
观察器在同 PID 第二次 exec 时指定本任务新空 pycache；保留官方 owner 与进程组。内部35秒从首次观察器 START 开始并跨该次 exec 共享；更早的启动与 payload 阶段由 provider 60秒 wall 约束。
三个 artifact 为 startup_roles.json、startup_summary.json、startup_source_identity.json；原 stdout/stderr 与 actual OS exit 另取。
根审/发布/实际字节回读之后才可构建和审核具体资源计划；当前不选择、创建、绑定或提交新资源。
后继计划仍须原账号 T4 STANDARD/research-3600s-128m-v1，submit wall-seconds 60、内部 35 秒、原文件/总额限制。
角色读取有界但完整性非无条件保证；未知链接、来源、I/O、超时或输出上限均保留失败，不换 key 重试。
失败或结束后按原 provision/job 身份正常 fetch/release；来源观察不授予生产 admission。
