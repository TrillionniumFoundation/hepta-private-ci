# Razr 025 实测状态与 026 修复进度

最后核验到的手机安装版本是025。新316模型的原Start仅点击一次，在业务交接前拒绝；新备忘录、购物和机票查询均未因此完成。026的两项代码修复已通过各自HOST检查，完整组合仍待回取回归结果、打包、签装和真机验收。

## 已确认的启动原因

实际025的配置判断接受316 profile，但启动资产检查仍经GeneralAppStartModelAdmission调用LocalModelEngine.requireHcsnModel，随后LeasedStemPhoneAssets.requireLegacy抛出“leased-stem requires distinct 316-F64 task consumer”。实际源补丁与完整原手机截图吻合。

026接入独立316双载荷检查，保留原RuntimeGeneration身份、StartAttempt与handoff。目前要求手动选择工作资料中的NotallyX，并在就绪界面说明该范围。

## 最新可核验状态

| 项目 | 实际状态 |
|---|---|
| 025同签名安装、738字节GPU配置 | 已实测，数据、配置与无障碍保留 |
| 新316手机业务执行 | Start拒绝，尚无新业务task ID |
| 026 typed Start组件 | 198项实际生产类HOST检查通过，ABI无豁免、D8通过 |
| 026携程初始化读取组件 | 91项行为检查、32项原EarlyCookie回归通过，保留16项方法依赖闭包 |
| 026完整JAR | 已合成，5个现有类改变、2个新增、2799个父类字节保留 |
| 完整JAR的791项回归 | MCP超时，启动及结果未确认，未用新键重复运行 |
| 026签名、安装与手机测试 | 未执行 |
| 新Hexagon316 R4 BASIC探针 | HOST准备完成，尚未实际执行 |

## 原虚拟屏幕会话释放

原helper终止记录已实际读取：release_requested，原因为owned_display_ttl，并明确要求独立屏幕和任务缺席核验。该记录没有被当作释放成功。

原025释放首先因旧Start基线过期拒绝。独立release-only r1随后实际验证原请求、拒绝记录、当前历史和进程，但在原控制器方法中因缺少PRE_ADMISSION_FAILURE_PROTOCOL常量失败。STATE保留真实拒绝绑定，仍为未释放。

r2只补上这一原协议常量。116项消费者检查、4项persist集成和15项实际driver方法回归通过。根节点尚未执行r2，也没有复点Start、补发stop或重置原STATE。源码见相邻026目录release-only025；仍须原terminal与两次新鲜、完整的屏幕、任务和进程缺席核验。

## 连接与后续

AI MAX连接曾恢复，完成上述终止记录和release-only r1；随后h的host_list、host_health、文件读取与进程调用均再次出现MCP request timed out。当前无法确认SSH或手机状态；这不等于主机离线或USB未授权。已发任务保留原幂等键，恢复后先对账。

当前组件含39368个F32参数、30个F64记忆参数，输入32维、状态316个F64值、71个readout特征和28个头。稠密部分为Adreno GLES F32，递归为Java StrictMath F64，HIA提供原生数值检查。它尚不是通用手机大模型或自主RSI。

旧GPU022和NPU024备忘录成功各有独立证据，新316路径必须单独通过。京东024完整树读取失败，携程024权限切换读取失败，026修复仍待手机验证。购物下单、机票查询、全APP后台测试、全部旧模型退役和最终清理尚未完成。

恢复后先核对未知作业并释放旧会话，再核验签装026；新建自有虚拟屏幕、手动选NotallyX、仅启动一次，验证实际推理、业务回读与资源释放。随后执行R4实际NPU门和其他APP回归。所有输入仍限定自有虚拟屏幕。
