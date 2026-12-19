# NDU 延续：计算入口与原作业的实际观察

观察日期：2026-12-19。以下只记录本次正常读取与只读探测，不重新执行历史科学实验。

## 当前可用性

- Colab 正常入口位于 `rog /home/qian-qi/.local/bin/hepta-compute`。本次 launcher 的 SHA-256 为 `9657640df4b870bbecf9973f9d1c314ae1fe61b131ac0f718e8fbb61d2d1c26a`，仍使用固定 v13 bootstrap。
- 实际 Colab 评估正常 exit 0；qiqian 已认证、CPU eligible、profile binding ready，但有 1 个现存 runtime，返回 `EXISTING_RUNTIME_REQUIRES_EXPLICIT_BINDING` 和 ready=false。本次没有分配、绑定、取消或释放这个 runtime。
- 实际 Kaggle 评估正常 exit 0；三配置候选 qiqian、sunfo、tomas 均返回 HTTP_ERROR 和 ready=false。此观察不判定凭据、配额或网络根因，也不触发账号轮换。
- desktop 的最新已成功神经实验原作业 `1a28ff2e54b-774e-9a10` 正常 succeeded / exit 0。其原 request 指定解释器 `/home/qian-qi/HeptaRuntimeTasks/ndu-embeddinggemma2-cpu-20261218-v6/venv/bin/python`。读取其身份不等于重新训练。
- desktop 默认系统 Python3.12.3 有 NumPy、无 torch/scipy；这只描述默认解释器。已识别的任务专用虚拟环境应单独使用。
- desktop 的只读 GPU 快照为 RTX4060 8188MiB；采样时1247MiB已用、利用率27%。这不是可独占GPU的承诺。

## 原协方差作业已知终态

原 job `desktop /1a2783fbe0c-10ced-1c97b` 现在返回权威 `timed_out`、exit124，终态出版已确认、完整持久日志长度均为0。它不再属于执行结果未知。随后在更新源码上的53/53测试资格应按其自己的提交和运行记录引用，不能由旧作业推断。

## 正常 Colab 执行合同

依据固定提交38a12d6bd2631c18ff9316236b129301fe766b10的已成功LP V2 runner与当前接口审计：

1. 将本次已冻结、全公开单文件程序通过正常文件接口写到ROG的新任务路径并核完整字节身份；源码上限262144B。
2. 使用正常 `hepta-compute plan --provider colab --account qiqian --accelerator cpu --timeout <本任务科学时限> --request-id <本任务稳定ID> --source <ROG绝对路径> --artifact out/<声明结果> --json`。
3. 只有当前正常入口完成可用性与身份绑定后，才使用同一request的 `execute`。不将旧ready或旧已释放runtime当作本次分配。
4. 按同一request `inspect` 与 `collect --max-bytes <冻结上限>`；按原request对不确定结果进行reconciliation，不换key重投。
5. 当前普通Colab入口拒绝私有输入，router wall上限600秒。ROG管理进程的MemoryMax/CPUQuota不证明Colab远端具有同义资源组。
6. 现存runtime的归属与显式绑定尚未核对。其占用不能由本次研究直接覆盖或释放。

本轮准备的独立完整episode校准是公开有限模型数值研究；可按新协议自行声明实际远端资源条件。若使用desktop，应绑定对应解释器/源码/输出目录与实际资源限制，不修改旧神经实验的执行合同。

## 原始证据

`OBSERVATIONS.json` 保存这次API终态、完整评估stdout、执行身份、launcher完整文件摘要及默认解释器探测。未包含SSH目的地址、私有配置内容或凭据。本次新科学执行数、cloud allocation数和binding数均为0。
