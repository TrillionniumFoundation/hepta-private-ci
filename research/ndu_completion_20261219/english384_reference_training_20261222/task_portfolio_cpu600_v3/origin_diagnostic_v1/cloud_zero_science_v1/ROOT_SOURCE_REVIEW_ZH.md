# Colab CPU600 启动 origin 诊断：源审阅

本提交固定一个新的零科学诊断任务 `ndu-colab-cpu600-origin-diagnostic-282018-v1`。
源包 blob 为 `74cbbb014338f83e654e929b9349bb8d35deadd7`，254087 B，SHA256 `eab86d3e45af666fbc6e56ed2fc3d68699a2660cd2d8008228c852b019e2b623`。
Root 已读完 cloud_code.py、prepare.py、runtime/io 与完整调度、预算合同，核对 18 个原字 payload 和 31 个内容接合。

## 执行范围

原 v3 已收集并释放，科学入口调用次数为 0；本任务不重放 v3。
三个 private 输入仅为固定诊断支持源码，共 21630 B；科学样本、模型、拟合与科学核心调用均为 0。
新本地材料化六文件共 44721 B，先编译四个 Python 源文件，再 create-only 写入，两遍完整读回与 metadata 接合。
正常 Router plan / execute / collect 使用原 colab / qiqian / CPU600 账户和资源 profile。
应用工作/收尾期限为 90/110 秒；provider 原 600 秒进程边界、CPU550/560、AS16GiB 不变。

## 诊断语义

原 allowed、maps_raw、same 函数以及拒绝条件不变。
增加模块逐项检查的 pending 字段，保留首次被拒的模块及路径形状，不读取被拒路径的正文。
已通过的六个本地回归只证明诊断改动保持原谓词，不能替代真实 Colab 启动观察。
一次 runtime snapshot 完成观测后即收尾。运行时被拒仍保留 runtime_admissible=false；诊断工具成功退出不代表科学任务通过。
初始模块顺序、输入/源码/两份 provider receipt 的全字节首末一致、最终双流与持久化结果都需从实际运行核对。

## 状态

本提交是执行前的固定源审阅，未声明任何实际 Colab 结果。
本地准备已获准按包内固定请求执行一次；接收完整实际准备结果后再启动正常 provider 调度。
此前原失败、已确认释放以及本地六例证据继续保留在父目录。
