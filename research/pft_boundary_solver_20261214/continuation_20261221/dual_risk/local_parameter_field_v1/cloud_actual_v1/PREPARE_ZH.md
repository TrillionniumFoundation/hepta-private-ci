# 标准 Colab 实际运行封装与冻结约束

执行前准备阶段使用 `FREEZE=None` 阻止实际工作，仅做 AST 语法检查。随后实际源码和候选已发布于 `fb041a61b1796128090b1babcad745d95bdfdc00`，actual manifest 为 `a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba`；launcher 只替换该固定配置，绑定后的 SHA256 为 `f01264133c5c38e7d3b24bc987202190876c89907b995798852d2252d9851f83`，共 13,950 字节。此段记录的是 plan/准备阶段，尚未 execute、安装依赖、下载模型或读取第三面板；launcher 自身发布后才允许原请求的唯一执行。

## 环境和预算

标准 Colab 源码上限为 262,144 字节、单次代码墙钟上限为 600 秒。本封装从 main 开始设置统一 560 秒工作截止时间，给日志、bundle 与最终回执预留 40 秒。创建隔离 venv、pip 安装、每个 HTTP 下载及实际模型进程都通过带硬 timeout 的子进程执行；各阶段分享统一剩余时间，阶段上限不是累加保证。

环境固定为 Python 3.13 加五个包：torch 2.10.0+cpu、transformers 4.57.3、tokenizers 0.22.2、NumPy 2.3.5 和 SciPy 1.17.0。六个模型文件是另一项输入清单。任务只安装到自身 venv。PyTorch 来自官方 CPU wheel 索引，其余来自 PyPI；只接受二进制 wheel，不进入源码编译。安装后逐项比较包版本并保存环境回执。间接依赖仍由 pip 解析，因此不将这些核心版本 pin 描述为整个依赖闭包的位级固定。

本次已核对的官方分发信息：

- [PyTorch CPU wheel 索引](https://download.pytorch.org/whl/cpu/torch/) 列有 `torch-2.10.0+cpu-cp313-cp313-manylinux_2_28_x86_64.whl`。
- [Transformers 4.57.3](https://pypi.org/project/transformers/4.57.3/) 声明 Python >=3.9。
- [Tokenizers 0.22.2](https://pypi.org/project/tokenizers/0.22.2/) 提供 cp39-abi3 manylinux x86-64 wheel，可由兼容的较新 CPython 使用。
- [NumPy 2.3.5](https://pypi.org/project/numpy/2.3.5/) 和 [SciPy 1.17.0](https://pypi.org/project/scipy/1.17.0/) 声明 Python >=3.11 并列出 Python 3.13 支持。

以上是分发可用性证据，不是新云环境已安装成功或总下载时间必然足够的保证。安装、下载或时间不足时保留失败，不替换版本或启动新身份重试。

## 固定输入与第三面板

冻结配置必须给出公共 repository、40 位 commit、actual manifest 路径与 SHA、候选公共目录、model profile 路径与 SHA，以及固定模型 revision。下载源码与缓存时逐项核对 actual manifest；读取已绑定 profile 中的六个模型文件 hash，再按固定 HF revision 下载和核对。

第三 corpus 只在上述条件完成且尚余至少 80 秒工作时间时才下载。使用 GitHub blobs API 的固定对象 `7dcb3a2d4cc3b48b6283dd46870bfeb78f88aac9`，核对 envelope、解码字节数以及标准 Git blob 身份；不读取动态 master。实际进程的 `--max-seconds` 使用剩余工作预算减 10 秒并受冻结 cap 限制，另设最多 5 秒外层终止余量。面板选择、科学阈值和候选不由 wrapper 修改。

## 统一结果

任何正常可记录的成功或失败路径都保留四个预先创建的固定日志、`TASK_RECEIPT.json` 和一个 `BUNDLE.zip`。bundle 包含实际输出的已有文件、下载身份回执、环境、失败说明及日志；它不重复打包模型和 venv。`completed` 只来自实际测量的 completion 字段，`all_scientific_checks` 单独记录，不把安装成功或进程退出误称为科学验收通过。

平台拒绝、timeout、模型/数据身份不符以及实际运行中的失败都按原身份保留。旧私有模式拟合的 provider failed 和输入后置检查未确认，不会因这次准备或后续实际运行被改写。
