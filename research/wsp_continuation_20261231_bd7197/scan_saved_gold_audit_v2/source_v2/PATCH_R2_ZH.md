# r2：区分标准库 URL 解析与网络导入

原 v1 唯一数据任务 1a2d127baea-5600-843 在 install_guard 入口失败，真实 exit1/complete/durable/terminal；尚无 NumPy import、builder、PCG64、预测数组解码或整数评分。原失败1324B/SHA785869bf3bf12de12a72216088f7c8bfc017065cc2b2c38cc3ad0feedaee58d7 全文保留于 R1_ACTUAL_FAILURE.json。

随后固定原 common/bridge 源的独立 startup-only 诊断 job1a2d12abb72-5600-868、digest31f9706b63b853ecd8d38e196c8c6de7d20e043043a35d4e470b9fc459f05304 真实成功，确认交集仅 urllib，已加载子模块只有 urllib.parse；NumPy/Torch 均未导入。这来自标准库路径/URL解析，不代表网络请求。

本修订把 import 禁用项 urllib 改为 urllib.request，并用完整模块前缀匹配同时检查已加载模块和后续 import。socket、http、requests、subprocess、模型包禁用保持，socket.* / 子进程 / 无绑定数据读写审计保持。它不删除正常联网限制，不清空 sys.modules、不修改 Python/NumPy 安装、账户或任何 SDK profile。

独立新 root 与 key 为 v2；原 v1 不重跑、不改写成功。除 guard 与 namespace、本文和原失败存档外，原数据构造、2排列、20预测数组、独立整数评分、90摘要、预算和原输入身份保持。r2仍是待实际 metadata 和 Root一次派发的新版本，源审不意味着成功。
