# CPU 编码器源码与真实环境资格

本批完成 CPU-28 源码冻结、独立源码审阅、实际源码准备、实际环境资格和根代理完整原件复核。源码 manifest 为 `9279fbd4994e70a142cbbf3f79d42a672355d1223e0d7f396717ec707cae4825`。源码准备 normal 为 `1a2b7ab4f1d-d253-3dea6`，环境资格 normal 为 `1a2b7ae7508-d253-3df0a`；两者完整成功，分别保留 314/0 和 124/0 字节 stdout/stderr。根核验完整 34 成员 ZIP 的 SHA、成员 CRC/EOF，以及实际 15 模型资产、39 包和 11 份 Transformers 源的准入记录。

这两次作业没有加载模型、没有新前向、没有选择窗口或读取新的目标。28 次实际前向与 N7 质量评估仍须独立执行。CPU 和 GPU 是不同执行后端；旧 Colab UNKNOWN 作业没有被改写为成功。

## 原件与路径

`source` 为原字源码；`actual_preparation_v1`、`actual_environment_v1`、`actual_readback_v1` 保留实际工具原件和完整产物。`.local.json` 是明确标注的执行工作区路径投影，只用于独立核验，并非原远端绑定的字节替换。仓库浏览时可按原件 SHA 找到相应文件；复跑读取器需要显式构建新的本机路径映射。

`root_review` 保存根代理只读核验程序与真实返回；没有重跑原 normal。`source_peer_and_recovery` 保存独立源码审阅及执行器替换造成的原件丢失说明。先前 Stage472 preflight 实际失败，现存缓存和失败堆栈保留；丢失的未提交结果没有被伪称恢复。后续数学复验另起 V3，并保留原尝试历史。

本次增量发布使源码、环境资格与恢复边界进入 Git，后续新增结果另行追加。
