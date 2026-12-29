# V37：完整依赖缓存实际恢复；离线准备的元数据定位缺陷已定位

本轮以 `5abbf5081c2fd3562a8369caf0c60ab0a436f038` 为发布基点。记录实际运行及其来源，继续推进 encoder → 同点 NDU → 十列回放 → 共享投影更新；尚未把环境准备、源审阅或缓存成功当作模型训练收益。

## 已完成的实际工作

固定 Range V3 的全部 75 个任务均首次以原 key 完成，正常返回 exit 0、完整耐久日志、stderr 0。新增正文共 **226,687,266 B**；根执行 IDs 0–8，独占委派执行 IDs 9–74。没有下载重试或另造 key 重放。同一组 39 wheel 的旧完整件和前缀继续作为原输入保留。

AI395 构建的完整运输 TAR 为 **227,420,160 B**，SHA256 `a0f2e6b9665d930da0d300ab8e7964b8e12849cc4fb888bf8982ebc5aefd6df2`。通过已存在且严格核主机密钥的 Mac SCP 路径传至台式机；两端独立 file-info 完整 SHA 相同。接收任务按固定 namespace 校验并耐久写入 375 个下载结果文件；另外原字写入 300 份真实 REQUEST/START/STATUS/LOGS，没有从结果重构启动原件。

| 实际步骤 | 真实 job | 结果 |
|---|---|---|
| AI395 运输包构建 | `1a2bca1cfd6-49c7-842c` | exit 0；4.026 秒；375 payload + manifest |
| Mac 完整 SCP | `1a2bca41960-49c7-849a` | exit 0；完整两流；目的文件 whole SHA 匹配 |
| 300 份 normal 原件写入 | `1a2bca571ef-49c7-84d6` | exit 0；300/300 原字读回 |
| 台式机运输接收 R1 | `1a2bca59525-49c7-84e2` | exit 0；38.888 秒；375/375 完整文件 |
| 缓存组装 | `1a2bca6c59f-49c7-8517` | exit 0；54.564 秒；39 wheel + 5 小资产 |
| Desktop V3 源码安装 | `1a2bc9f8275-49c7-8396` | exit 0；42 源文件、27 AST；0 科学调用 |
| Desktop V3 CONTROL R1 | `1a2bca13c95-49c7-840b` | exit 0；真实准备请求与原冻结 pin 相同 |
| Desktop V3 离线准备 | `1a2bcaa1da9-49c7-85b9` | **exit 1**；53.746 秒；0 pip、0 模型、0 目标读取 |
| 39 wheel 只读定位 | `1a2bcacc676-49c7-864d` | exit 0；39 whole SHA 与 39 顶层 METADATA 原 pin 全同 |

缓存组装验证了 75 个不同正常任务、真实响应范围、全 44 个完整对象及原始输入前后身份。完整对象共 **289,804,235 B**，模型权重复制为 0。组装原归档 **562,218 B** / `6f81a61417818a2e6af404eab82b7af5886a7d4f9ce752e9b2c64a4a2241d950` 已完整读回：624 个成员，1,283,458 个展开字节，逐成员 SHA/CRC/EOF 一致。正文 wheel 与模型权重保留在运行主机，发布的是可核对的控制、来源及实际原件。

## 已定位、正在修正的真实阻断

V3 已完成全部 44 个缓存副本的完整校验，随后在 `validate_wheel` 的单一 METADATA 选择处退出。旧代码以 `endswith('.dist-info/METADATA')` 搜索整 wheel，误计内嵌第三方库。

实际问题唯一来自 `setuptools-80.9.0-py3-none-any.whl`：共有 17 个后缀匹配，其中 16 个属于 `setuptools/_vendor/`，只有 1 个顶层主 distribution 元数据。正确顶层文件为 `setuptools-80.9.0.dist-info/METADATA`，6,572 B / `7f890ca8dbc16b63b568c89312ed6a7f9f0a79d0b2b7f3c83bf796ac3d930615`，精确等于原冻结合同。其余 38 个 wheel 同样具有唯一、原 pin 匹配的顶层元数据。

因此修正方向是精确选择 wheel 顶层 distribution 的 METADATA；继续保留原完整 wheel SHA、metadata SHA、名称、版本、展开大小、39 包集合及资源约束。V3 的完整失败、19 成员归档、源前后身份和零安装记录均保留。新的准备版本另行冻结和运行，不能将本次失败改写成准备成功。

## 审阅修正及历史保留

运输接收补齐目录链与同 inode TAR fsync。随后对异常恰在成功赋值之后触发的窄窗口，新的 receive R1 和 normal materializer 都显式复位成功状态，并在最终结果要求无错误。已实际执行的旧 build 源码保持原字，其实际成功返回无错误；没有重跑来替换历史。第一次 local 备份遇容量不足的零字节前缀也保留；旧根证据仅逐件 SHA 核同迁到本地内存盘，原路径保留链接。

Range 1–4 初始参数封套错误均发生在 H dispatch 前，原错误返回保留；纠正后各固定 key 只有一个实际 GET job，不把这些参数拒绝计为下载或成功。

## 与原研究目标的距离

基础依赖传输和整包恢复阻断已由实际结果闭合。新 Desktop 准备仍需修正上述顶层元数据定位并成功安装；然后才依次取得两次真实 F、同点 NDU 的真实值与十个 cotangent、十次真实 R，以及完整重新生成的共享 W 候选端点。源码中的一次有限提案、条件伴随、J/四 H 词比较，仍不能替代全模型 hard generator 梯度、样本外收益或全局 NDU 最优性证明。

Colab/Kaggle 的上一轮真实可用性记录见 V36：Colab keyring/AuthRequired，Kaggle readiness 的连接失败保留为失败/未知，没有另造云分配。当前恢复使用已授权的 AI395、Mac 与台式机；没有小时续研自动任务，也没有用作业 timeout 声称完成长时研究。
