# Razr 026：已构建的启动与携程初始化修复

026完整JAR的791项实际主机回归和unsigned APK构建已通过。旧025 Notes helper的A2释放也已实测通过。最后实测安装仍是025，026未签名、未安装，手机业务验收未完成。

## 应用修复与包内容

GeneralAppStartAssetAdmission分派旧资产与316路径；LeasedStemStartAssets验证stem、phone-head、配置来源和原RuntimeGeneration。原StartAttempt与handoff保留，当前仅接纳手动选择的工作资料NotallyX。198项实际生产类HOST检查通过，测试Android框架端口没有打入APK。

携程修复限原认证初始化prepare请求，保持cookie、Binder、任务、资料身份和绝对期限。不一致样本被完整丢弃，仅一次完整重读；没有重放输入或扩大清理权限。91项行为、32项原EarlyCookie回归及16项方法依赖检查通过。

组合JAR共2806类，其中5个现有类改变、2个新增、2799个父类字节保留。791项回归在最终组合JAR上实际执行；原025基线复现的1项检查单列。正式APK有48项内容，仅manifest、build identity和classes.dex改变，45项原字节保留，没有新增载荷、权限或组件。ABI零豁免、JSON ABI和synthetic class/DEX检查通过。原有模型、JNI及依赖DEX保持025原字节。

## 原025会话释放

release-only025源码只对应原025的一个requireLegacy拒绝。r2通过135项HOST检查后，根节点实际执行A2：原terminal与两次新鲜的完整屏幕、任务、进程缺席核验通过，没有新Start、stop、手机输入或历史重建。原业务失败和cleanup_known=false保留。ACTUAL-A2.summary.json为去除私有身份的摘要，原字节hash单列。

## 证据和未完成项

qualification/ACTUAL-COMBINED791.summary.json及package/ACTUAL-BUILD.summary.json来自根节点完整读取的原结果，记录原件大小与SHA256。SOURCE-PROVENANCE.json区分冻结原源码、从原源文件对生成的补丁和仅参数化归档路径的公开副本。公开源码不能代替私有设备绑定或真机成功记录。

后续须完成原密钥签名、保留配置升级、实际026控制器绑定，以及自有虚拟屏中的单次Start、实际推理、独立业务回读和资源释放。Hexagon316 R4仍待真机数值与真实profile事件验证。本目录没有将旧NPU024成功计入316，也没有宣称通用foundation model、自主RSI、购物/航班或全APP验收完成。
