# 根审阅与精确差异

此文件记录源码审阅，未产生新的构建、签名、安装或手机动作。

根执行者已完整审阅原两个 scope caller、原 SelectedUnassignedRecents 与 PublicDormantRecentRead 的相关构造及 finish/requireCensus 规则，以及本目录的 source/build_scope_discovery_r1.py、reproduction/REPRODUCE.py、PUBLICATION-SCOPE.md 和保存源清单。

新增 source/scope-discovery.patch 是原 HOST 3398 字节差异的精确副本，SHA256 `88e0b08804f6c21d5ecaea60842c0ee4a37eb6cee081ee232e2f98e043b37f40`。它只增加私有 helper、替换两个指定调用点。helper 保留同一 observed raw、live、clock、began/deadline、monitor；不创建 OwnedPair 或执行能力。

合并器对两个 caller 执行原调用及四个参数装载的逆变换，要求恢复原指令流；另有39个原方法保持不变，即原方法共41个。实际 HOST donor 已通过有限回归和独立复现；当前发布没有再运行这些实验。

完整检查点已从已保存文件恢复，root 逐一核验原清单的44个文件，共489880字节，无额外未登记文件。六个封包、独立验证及签名源码和原28项本地检查／4项预期拒绝记录现已加入本目录；七份重新编码的工具响应仍只留在原归档，未当作原始HOST结果发布。

root 已审阅 product033_contract.py 及封包、独立验证、签名准备与签名器对实际032的完整差异：固定一个类、两个原方法及一个私有helper，原39方法和2838其他JAR条目、十五个032生命周期类、八份prepared-input overlays与51个APK payload继续要求原字节一致。D8原命令及json-20240313.jar依赖名保持，版本更新限定到明确版本字段。签名凭据载入及原工具隔离助手没有改动。

这是源码与恢复核验，未执行新的Android构建、DEX生成、签名、安装或手机操作。原HOST最后一项下游分支审计仍UNKNOWN，须在恢复通道后读取原作业结果；没有033 APK或新安装资格。
