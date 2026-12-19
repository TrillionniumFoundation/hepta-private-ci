# EPIC18 显式后继：ROOT 实际派发与启动失败

源码 f219101c32f6a76d1265359de80a530282e1d652，原字 39,378 B；完整 source、16声明/19单点正反替换、八个未变核心函数与新历史核查/主流程均已审。九份正常原文分别从固定 Git 回读与 binding 内原字比较；CREATE只含四支持字段，base64解码逐字同 source，PROCESS stdin 同完整 binding。

正常 H source write 成功；第一次完整读取连接关闭255，第二次以同 version 读取全部39,378 B，base64和SHA256均匹配。宽整数只保存在原H文本，未用JavaScript重新序列化。
正常 process_start 返回 job 1a28becff0a-774e-6cbb、request digest 87a0b20c2088169d5406408fc61a571fe02ade20020bf4c03caa49336092c4c9、launched/systemd。
两次 status 读取分别连接关闭及SSH deadline，均未当业务终态。
第三次正常 status 权威返回 failed/exit127、terminal_publication_confirmed=true、timed_out=false。
launch_error 明确为固定 /home/qian-qi/HeptaRuntimeTasks/ndu-natural36-desktop-20261217-v1/venv/bin/python 路径 No such file or directory。
这只确认本次目标程序启动失败，不表示数据或模型已执行，不反向改写更早未知任务的历史。
process_read 本次也连接关闭255；没有声称收到了完整stdout/stderr或本次业务receipt。

本次资源请求仍900秒/1GiB/CPU100/nice5，计划八个1MiB范围；没有提高预算或换解释器。
更早18v2 unknown/cost=null/current_process_quiescence_verified=false 与原phase18 failed2全部保留。
e302候选虽已另行准备，但不能把这个已缺失解释器当可运行环境再次启动；环境完整性与正常恢复需独立解决。
本次原正常 key 已绑定失败任务，不重放成新成功。后续明确新尝试应保留本次failure与真实环境恢复依据。

本页是实际失败交付，不是8MiB完成、全视频组装、publisher MD5、P/E或模型训练通过声明。
