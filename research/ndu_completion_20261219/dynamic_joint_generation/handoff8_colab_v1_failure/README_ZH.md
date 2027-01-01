# handoff8 首次真实 Colab 运行：失败原件

原请求 ndu-memory-handoff8-282018-colab-qiqian-v1 已通过正常计划、唯一提交并取得 REMOTE_TERMINAL。实际 provider 状态 failed，submit_attempts=1、cloud_execution_stopped=true；native execute exit 0 只表示路由成功返回终态，不表示科学运行通过。

第一主因在 raw32_generation_handoff.py 的 admit_handoff：内层 compute 在读取 evidence 后又赋同名局部变量，Python 在首次读取处抛 UnboundLocalError。H0 已开始，0 次 tick/STOP/block/decoder；两次完整参数快照已发生，复制 7166208 B，费用/前缀不删除。worker 保留完整主异常、已保存原字和状态，source/input 前后相同。

外层 owner 将 FAILED candidate_return=None 送入只接受成功的验收函数，另触发 TypeError；该二次错误独立保留，不能替代 worker 主因。后继源码修复变量绑定，并在独立 storage/identity 检查前保留 worker 第一原因，仅 PASS 进入成功验收。

正常 collect 返回 COLAB_ARTIFACT_CONTENT_MISMATCH；20 件已经输出的原文件共 6212027 B 已按实际 manifest 全量核对。还有 6 件正常未收集，详见 FAILURE.json。原 WORKER_RESULT 的内容嵌入原 OWNER_RESULT 中，不能将这个嵌入值声称为缺失文件的独立原始副本。原 SOURCE 本地提交副本也不用于填充缺失的远端输出。

本目录保留原完整42件SOURCE包、原 OWNER_RESULT、独立失败摘要及正常计划/执行/收集/检查的完整终态原件。原私有 RAW/META 继续保存在已列正常 outputs 路径，没有把完整权重发布到本目录。下一次修正运行使用新 request v2 和新 SOURCE 身份，旧请求不重放。
