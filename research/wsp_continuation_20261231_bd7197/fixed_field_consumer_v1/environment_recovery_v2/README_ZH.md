# Consumer 环境原件恢复

本包记录一次已经成功的环境 metadata 的原字恢复，不是再次执行 metadata 或消费者。远端 ENVIRONMENT.json 为 774,192 字节，SHA-256 为 3068326edcd278d733e3dbe65245553f52542f6ac25d96afda5f19b66364478a。旧临时目录随容器重建丢失后，Root 明确授权重新只读；本次执行 1 次 file_info 和 12 次固定 version 的 binary_read，每块立即落盘、fsync、读回并核 SHA，拼接后核完整原 SHA。

完整 57 成员私包已保存 Library v0，包含原 JSON、12 块、实际文件工具请求/返回对象与逐块清单。工具返回是 JSON 序列化原对象，不是网络传输 wire bytes。旧成功首块读取与临时副本丢失的事实保留；本次没有新 H process、runtime probe、模型或消费者调用。

原观察报告 Python 3.12.3、NumPy 2.3.5、SciPy 1.17.0，3,503 个运行库描述共 239,864,568 字节，producer 的 all_hashes_equal 为 true。此次独立检查仅确认描述的类型、唯一路径、总量和保存原字；原 exposed64 归档不在重建后的本地临时目录，因此没有重新独立比较原归档的 3,503 项。实际 venv 解释器与当前 base executable 的解析路径在原记录中分列。

qualified 与 scientific_execution_admitted 均仍为 false。该观察不是完整 OS/迟加载库闭包，也不授予任何新的科学执行资格。原私有环境及工具版本字段不进入公开 Git。
