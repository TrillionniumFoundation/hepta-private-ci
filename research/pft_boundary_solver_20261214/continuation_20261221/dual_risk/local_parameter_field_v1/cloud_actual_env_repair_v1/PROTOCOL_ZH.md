# 标准 Colab 环境封装修复：执行前协议

本目录仅修复已知的隔离依赖引导失败。科学源码仍固定提交 `fb041a61b1796128090b1babcad745d95bdfdc00`，实际清单仍为 `a1568e825cadb79e7324d4094e5864a430d26d24a6a25b55266cab365ca70dba`。候选、六个模型文件、五个科学包版本、所有阈值和面板定义保持原冻结身份。原请求 `pft-local-field-actual-95e8-v1` 已结束并释放，不能重放；新修复请求必须在本源发布后由主代理明确登记和授权。本文件写入时没有新 Colab 执行或第三面板读取。

## 已确认的失败与证据边界

原封装在 `python -m venv` 内启动 `ensurepip --upgrade --default-pip` 时得到返回码 1。该阶段耗时 0.1149566910 秒；原科学进程启动数为 0，第三语料下载尝试数为 0。原始任务回执、四个约定日志、两个平台日志及 ZIP 均已取回。全部原始字节私存，公开文本只将专属云任务绝对路径替换为 `[OWNED_COLAB_JOB]`。

原日志没有 `ensurepip` 内部 stdout/stderr，因此其更深层原因仍未知。CPython 3.13 的公开 `venv` 实现使用 `check_output` 捕获这一子进程输出，CLI 失败路径只打印异常摘要；这说明为何可能只留下返回码，不等于已经证明旧云镜像的具体内部缺件。不能推断权限、网络、pip 缺失或平台限制是确证根因。

## 唯一环境变更

1. 用 `python -I -B -m venv --without-pip` 创建独有环境，显式不调用失败的 `ensurepip`。保留原始异常，不在旧环境中重试。
2. 检查 `sys.prefix` 指向所建环境、与 `base_prefix` 不同、用户 site 被禁用、系统 site 未启用。
3. 从官方版本化 URL 下载 pip 25.3 zipapp，固定 1,721,080 字节与 SHA256 `e6f15b8635aae29aa2aa3d5c0e5b19d8998f8012664ce091d79ef2ef0d6b25e9`；不依赖宿主 pip，不动态选择最新版。以环境 Python 直接运行该 zipapp 的 CLI 安装原五个固定包，pip `--isolated`、网络 `--retries 0`、仅 wheel、无缓存。torch 仍使用官方 CPU index，其余包使用官方 PyPI index。
4. 安装后核对五包版本并实际导入五包，确认模块文件均位于所建环境。环境预检查、隔离检查及包版本回执加入原 ZIP 留痕流程。

pip 官方将 zipapp 标为 experimental；这里是有限研究环境的显式选择，不声称生产环境保证。zipapp 的固定版本、大小和字节散列同时校验。没有采用 `--break-system-packages`、系统 site 注入、共享环境覆盖或权限绕过。

## 固定预算与失败留痕

平台总时限仍为 600 秒，封装共享工作截止仍为从入口开始 560 秒，留 40 秒打包收尾。每次下载最大 90 秒，环境创建 20 秒，隔离检查 10 秒，bootstrap 版本检查 10 秒，CPU torch 安装 180 秒，其余四包安装 120 秒，完整导入检查 20 秒；每项都受同一个剩余预算约束，不把分项上限相加当作另加预算。

在模型逐文件身份通过且剩余时间至少 80 秒前，不下载第三语料；实际测量预算仍为 `min(120, remaining-10)`。没有候选拟合、参数调整、备用起点、额外面板或自动任务重试。任一阶段失败即写原四日志、失败 traceback、已有产物和统一任务回执；平台完成与科学 `completed`、`all_scientific_checks` 分开报告。新环境若仍失败，不自行更换账号或新身份连续尝试。

## 执行前的最小检查

`check_environment.py` 在 ROG 的独有空目录只执行一次环境创建、固定 pip wheel 的离线安装及隔离导入检查。它不读科学输入、不导入模型、不评估文本。结果 `ENVIRONMENT_CHECK.json`：Python 3.14.4，三阶段返回码均为 0，墙时 8.0710273678 秒。这证明 zipapp 向独有环境安装和隔离检查在该主机可执行；它不代替 Colab Python 3.13 的实际环境验证，也没有安装五个大科学包。

准备阶段最初把版本 URL 写到上级目录，得到一次 HTTP 404；随后查询官方目录后改为 `/pip/zipapp/pip-25.3.pyz`。该下载失败与修正保留在准备记录，不是云任务或候选拟合重试。正确 zipapp 获取及只读解释器探测耗时 6.8154759319 秒。所有包和临时环境仅存 ROG，未占用共享执行器安装空间。

## 一手来源

- [pip 官方安装文档：版本化 standalone zipapp 与 experimental 边界](https://pip.pypa.io/en/stable/installation/)
- [官方版本目录](https://bootstrap.pypa.io/pip/zipapp/)
- [固定 pip 25.3 zipapp](https://bootstrap.pypa.io/pip/zipapp/pip-25.3.pyz)
- [pip 25.3 wheel 的 PyPI 发布与 SHA256](https://pypi.org/project/pip/25.3/)
- [CPython 3.13 的 venv 实现，说明捕获输出的机制](https://github.com/python/cpython/blob/3.13/Lib/venv/__init__.py)
