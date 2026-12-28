# Colab 投影执行修复与真实输入恢复

本批次的实际结果是：Colab V2 的三项源码阻断已修复，固定 14 组协议资格实际通过；两条开发样本的八份原始观察数据已完整恢复；台式机当前的输入与模型存储状态已重新核对。实际 foundation forward、NDU 同点五列反向和投影参数 reverse 仍待执行，不能由协议结果替代。

## Colab V2

完整源码在 `SOURCE_ORIGINALS.zip`，含 133 个 payload 与根 manifest，共 134 个成员。SHA256 为 `c54591928c23d15ae83fe91f5b937ecc3c59491fd96810ab449e952b20b3e6f6`。根 manifest SHA256 为 `55e0f7058d0b6b702b27cd59a1464f174bd4ddcc77fc6fccdee17d2bd2dde38e`。选取的可读控制入口另列于 controls；完整程序以 ZIP 与 manifest 为准。

独立同行完成 882 项身份与静态检查。三处修复分别是完整 origin 元数据的 list/tuple 规范 JSON 比较、实际 science 包补入原 501 字节 NDU source pins，以及产物 manifest 写入和全字 hash 后采样并校验父进程耗时。旧失败与旧 release 保持历史原件。同行结论的范围是源码准入，不代表云端部署或模型成功。

根单次执行 `controls/qualify_release.py`，正常退出 0。14 组中 8 组为预设拒绝；三个控制模块以外没有导入科学代码，没有模型、provider 或 native 调用。完整 32 成员 ZIP 为 36,003 字节，SHA256 `05a847b154418ebd5426bba74c6eb8d7b463c73c6c7829a8f816c40420f51473`。根读回检查全部 request/return、成员 CRC/SHA/原字、源前后相同及正常退出，没有重跑候选。

科学定义仍是：每张原始 observed packet 的四次真实 foundation forward；reverse 从同一 forward 的 W、hidden、mask、pool、norm 与完整种子重建投影图，四次投影、四次 pooling、一次共享 W VJP。它对已存在的末端投影权重求导，不自动构成一次优化更新。

## 真实观察输入

从已提交 Git 原始 SOURCE_READ 工具文件无损恢复 P18_08、P31_06（原 ordinal 2/3）的文字、图像、声音、视频各一份，共八份、95,694 字节。每一份都核对原 Git blob、完整 base64、offset/EOF、原 manifest 的大小与 SHA。没有重新选样、请求媒体或打开新 target。

原始 NDU packet 身份来自已完成并独立读回的 GC V1R1 实际结果；绑定文件保留该结果的精确 SHA 与原路径。后续 NDU caller 仍须用冻结的 admit_packet 校验完整 packet 与新的 encoder ticket，不能拿旧 embedding 或旧 cotangent 代替新 forward 的返回。

## 台式机当前状态

只读正常作业 `1a2bc2f6e0b-49c7-6efa` 退出 0，完整 stdout/stderr 为 7,283/0 字节，耗时约 12.55 秒。八份原始观察数据仍在且原字相同。15 个预期模型资产中 10 个存在并原字相同，包括 1,488,915,288 字节的权重和两个 tokenizer 文件；五个小配置/文档缺失，旧虚拟环境 Python 不存在。旧 admission 只是历史来源，不能证明当前环境完整。

台式机可用内存与磁盘已由另一只读正常作业记录。正在制作独立标记为 desktop CPU 的执行入口，恢复缺失的小资产与软件环境并复用已校验的大权重。Colab V2 源码不因此改称 desktop 配置，旧 ROG UNKNOWN 作业也不改写为未启动。

## 下一条实际计算链

同一个共享投影 W 的完整 N2 梯度需要两张新的 F 票据，且两次 F 之间 W 不变。新 NDU 图一次消费这两行的新 embedding，生成全局 J 与四个 H 对每行 embedding 的 cotangent。每列分别经过两个原 R，再按声明的数值格式合并为共享 W 梯度。首先完成 J 的实际闭环，随后完成四个质量约束列；完整结果必须保留 F64→F32 种子转换。

协议通过、源码审阅、资源可用与实际数值成功分别记载。当前没有全自然数据收益、全模型训练完成或所有 blocker 已关闭的声明。
