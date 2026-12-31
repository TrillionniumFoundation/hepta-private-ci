# Razr 025 本地后台执行：实际拒绝已定位，026 修复推进中

025 已安装并通过原 UI 保存316状态GPU配置，但新的备忘录Start在业务交接前被拒绝。业务task ID仍为空，没有新316 GPU前向、笔记目标或新NPU成功。此前022 GPU与024 NPU的笔记成功保留各自身份，不能替代此次结果。

## 已定位的启动原因

已读取精确025源码、实际JAR与完整原始手机PNG。`LocalRuntimeConfig.hcsnConfiguration()`对leased-stem返回true；之后`LocalModelEngine.requireHcsnModel()`进入`LeasedStemPhoneAssets.requireLegacy`，抛出`leased-stem requires distinct 316-F64 task consumer`，与手机原界面完全一致。旧gate只接受旧HcsnModel与旧单载荷哈希。

026候选新增独立双载荷typed准入，保留原runtime对象身份、前后source-currentness、closed/settings屏障，以及原StartAttempt。实际候选JAR上198项检查、严格ABI零豁免、JSON ABI与D8通过；HOST框架适配件未打入APK。候选UI明确提示手动选择NotallyX工作资料。尚未签装或通过真机业务。

## 原会话与实际退出证据

原Start仅一次，主屏和外屏输入为零。恢复连接后的两次capture在900秒期限过期后的加锁前检查处拒绝，不能据此判断锁竞争；原inode锁检查成功。原release取得锁后因`original Start baseline is stale`拒绝，STATE原字节未变。

随后只调用原协议读取手机`terminal.json`一次，实际记录`status=release_requested`、`reason=owned_display_ttl`，释放API与电源租约释放均未报错。其`release_verified=false`，明确要求独立任务、display、process缺席；原回执已取得，但整体释放仍未完成。正在资格化release专用兼容修复，将历史Start真实性与当前资源的新鲜观察分开，不修改原baseline，不增加输入权限。

## 其他实际进展

- 025 APK为58929267字节，SHA256 `2cf5215b6cae7e38c8273e8f3f5f7c7e9621f4bb64a8f9556b7082fc219ba1c8`；安装保留数据、配置、无障碍设置，没有Activity启动或界面输入，APK无INTERNET权限。
- 025实际JAR的470项旧路径检查、controller的53+122+60项HOST检查通过；这些未覆盖到此次真实Start缺口，保留失败事实。
- 携程原失败是权限页退出期间不一致读取。026候选限定原prepare、原deadline、完整Binder/cookie身份，丢弃旧样本后只完整重读一次。恢复源码漏掉的三处既有EarlyLaunchCookieBridge调用已经补齐，16项方法来源检查通过；实际业务回归仍待完成。
- 京东仍在可见轮播child缺失处阻塞，没有查询成功或可用的输入授权。
- Hexagon R4仅将DETAILED profiling改为BASIC，完整33文件源码已在[640afea3](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/640afea3ddf4f7147ad9f93b0996575b307712c0)发布；数值、真实正3004、期限和退出条件保持，真机执行仍待完成。

## 能力与来源范围

当前组件为39368个F32参数、30个F64记忆参数、32维已识别数值输入、316个F64状态、71维readout特征及28输出头。稠密部分使用Adreno GLES F32，递归部分使用Java StrictMath F64，HIA提供数值检查。它尚不是通用语言/手机foundation model，自主RSI、跨App泛化、购物下单和航班查询尚未完成。

AI MAX正常设备通道已恢复；历史tunnel/SSH错误不再描述当前连接。`ACTUAL-PROGRESS.json`保存原件大小和SHA及最新事实。`offline_checkpoint`与早期gate测试保留当时审阅范围，后续精确源码结论以上述实证为准。设备身份、原始手机界面和签名支持材料不放入公开仓库。当前未达到仅保留最终方案的验收条件。
