# V3 临时稿丢失后的源码恢复边界
本目录是依据重新读取且 SHA 一致的 V2 原件重建的新 SOURCE ONLY 候选，不声称恢复早期 V3 的原始字节。
原早期草稿据会话记录曾有 local 6d221c/0；后置元数据 local 33bab6/1 失败。当前 /tmp 与函数 store 已重置，二者原始工具回包未在此次恢复中重新取得，不能替代真实原件。
此次实际 file_info 显示原 V3_SOURCE_PREPARATION_REQUEST.private.json 与原 v3 目标不存在；未据此断言旧 preparation 从未启动。
当前 API process_list_page 返回 durable inventory source entry bound exceeded；旧 process_list 观察未返回并已终止等待。旧 preparation 的 job 身份未恢复，本次未重发其 key 或重新启动其请求。
当前明确做的是新文件构造、AST 与字节保存。没有 build_payload 执行、系统角色读取、provider 选择/分配/提交、checkpoint、模型或 ABI。
已重新核验 R9 的持久 evidence_delivery_v1 及公共 manifest；原 failed/1、release/0 与归档均不改。
候选的完整源、builder 最小差分、30 个固定角色和严格有限读取门交根代理重新审阅；新源身份以本目录 manifest 为准。
