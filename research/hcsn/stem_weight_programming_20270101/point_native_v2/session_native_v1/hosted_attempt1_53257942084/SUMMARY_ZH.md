# Session hosted 首轮：环境探针失败

Run 53257942084、attempt 1、job 164930043584；source 1431fa6d73651b8681962e6f42edf3257ba54109。
这不是本地 local attempt1 的11项错误重跑结果，也不是11项Session测试失败。

## 首个实际错误

NumPy 2.3.5 安装成功后，环境信息探针直接读取 fcntl.__file__，触发 AttributeError。
该属性不是内建模块必须具有的属性。异常发生在 seals 字段求值前，所以本次并未记录六个封印常量是否存在。
实际物化与Session资格两步骤均为 skipped；0 模型执行，未产生 MATERIALIZATION、RUN_RESULT 或 Session RESULT。
唯一上传原件为 session-python-dependencies.json；原ZIP共1成员，不补造不存在的资格记录。
该依赖报告记录 CPython3.12.3、Linux x86_64 与 NumPy2.3.5；不能据探针失败推断封印能力不足。

## 原件

native-session-53257942084-1.zip 保留 GitHub 原始18,808字节，SHA256 ece23496e5b9cd2cbe9839001d1be4a19e4bf5188bf4e704162df5ec8b34c374。
GITHUB_RECORDS.tar.gz 保留完整 job.log、run、首attempt jobs、artifacts 与实际steps原始工具记录；摘要列于 ORIGINAL_MANIFEST.json。
job.log 另以原UTF-8文本保存，SHA256 fee3d96dbf233037a20a6cc5e744dc2e6488e8b77ba5970855aa7149605918f0。
Node punycode/url.parse/Node20弃用警告也保留；上传步骤成功。

## 后续候选边界

另一个小阶段仅将探针读取改为 getattr(fcntl, "__file__", None)，并将新实验事件的 before 限定为本轮 source 1431fa6…。
六个封印常量的 hasattr 记录、NativePointHead 封印、所有23+22输入、原11项面板与point opened-only工作流均不变。
后续只能以新事件/run身份记录，不能覆盖这次失败；本包没有触发任何重跑。
