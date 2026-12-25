# 独立 CPU PyTorch 环境：一次实际安装结果

固定源码 `0301d9ecf18ad1b08f536c86abd9edda461e4ee6` 已在已配置主机 ROG 完成一次隔离安装。权威任务 `1a297de049f-d253-300e` 为 succeeded / exit 0，输出完整、持久且终态确认。实际安装 UTC 2026-12-21 09:10:40.256764 至 09:14:51.358745，耗时 251.101976557 秒。

新虚拟环境实际导入 CPython 3.14.4、Torch 2.14.0+cpu、NumPy 2.3.5。Torch 与 NumPy 模块均来自本任务新 venv，完整 12 包版本均与预先发布的 wheel 锁定清单相同。`pip check` 返回 “No broken requirements found.”。venv、离线 pip 安装、依赖检查、包列表、版本与模块路径验证五个命令全部 exit 0；源码及 wheel 清单的首末 SHA256 相同。

## 原件与同步核验

12 个官方预编译 wheel 共 225,161,770 字节，下载后逐项核验大小和 SHA256；随后离线、只用 binary wheel、强制哈希安装，没有自动重试。远端 wheel 与实际 venv 保留。完整安装 evidence 的 38 个 manifest 成员及 MANIFEST 自身共 39 文件已经逐字节同步到本地。其中完整 pip report 为 165,934 字节；本地独立回读审计 exit 0，确认 12 个 pip 安装工件的版本、文件名、哈希和所有 evidence 身份。

原 evidence MANIFEST SHA256：`b304eb98cda6ea4de6dbb4fca0a37be549a08f648e18d711b4e62948003f06ce`。

安装 RESULT SHA256：`85fa87a71cf9ee0829a41528ca2ec34f747ecd99f2e5cf727c4d15e7aac493a9`。

完整 pip report SHA256：`ed5349dbe8ee1eca63104b1af06c5d65f4c0f36494f0c6466ec01c3f67dbe7a7`。

原始 launch、终态、完整 stdout/stderr、分片读取收据、安装命令结果和独立回读程序均保留。安装前两个文件传输失败分别是新父目录尚不存在和严格 base64 拒绝换行；失败回执已留存，修正传输后先验证源码/锁文件远端 SHA，再启动唯一安装。这些文件传输不是安装执行重试。

## 范围与后续入口

本轮只建本任务专有 venv，不修改系统包、驱动或旧环境。启动请求为 660 秒、4 GiB、CPU quota 200%、nice=10；没有另读实际进程 nice。CPU wheel 的 CUDA/HIP build 均为空，cuda_available 为 false；这不能用来判断主机 GPU 本身是否可用于其他软件栈。

没有执行张量计算、模型前向、反向或训练。这个结果关闭“缺少可用 CPU Torch 环境”这一依赖，训练数值正确性与后续训练结果仍由各自预先发布的资格和实验决定。

完整原始回执由本任务归档保存；本公开投影不携带私有连接参数或启动 nonce。

公开清单首版误把正在写入的MANIFEST自身记录成零字节成员。root逐项回读发现这一处清单错误，保留首版和发现记录后，重新生成排除清单自身的两成员清单；真实安装原件81成员及安装evidence均核对通过，安装没有重跑。
