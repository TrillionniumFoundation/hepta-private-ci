# NDU 盒域 HIA 组件：根代理发布复核

执行前完整读取50行HIA、100行输入/有理oracle、225行driver、机器与中文协议及同行源审，核对全部冻结SHA后授权唯一资格。协议为 `09f0bb6614034f83e9a00c1be4c02f1a9725d86f5463a043fa36cc3536bc61b7`；实际源、输入或阈值未根据结果调整。

执行后读取原qualification、真实工具exit0、完整同行结果审查及包说明。发布前逐项核24成员、233,060字节及原manifest；复制后字节不变。发布目录含25文件、237,008字节。实际结果SHA `37f5a185a57d2c53c4652e58a33173ca17d040844c6dc21d321d13302e5cc6f0`，ELF SHA `8e1e89768c968ba059f74ba1a28a82ddb440da7820cc6673c07376d5aeb6929f`。

独立解压原observations gzip，核2,833,251字节、18,760行及SHA `9dfd29492342ab0a6bdf68a50da0aaad326a67bc7500712ef275fc86fc73347e`。资格记录为9380次派发/完成、状态1/0/2分别6022/3343/15、另32次host拒绝。同行已逐条重聚合实际参数流与事件配对；根代理没有重新运行oracle、编译器或ABI。

主进程wall2.220747319秒、CPU2.119642597秒、RSS25,068KiB，单CPU、nice10。512MiB是每进程地址空间限额；没有cgroup OOM计数或远端durable-job声明。build receipt保留生成阶段的native_emitted_not_executed字段，后续原资格与日志绑定同一ELF提供真实执行证据。

## 发布目录说明

此目录精确复制原`ndu_box_monotonicity_native_public`包。原README内“完整目录/相邻_public”的措辞描述最初归档布局；当前公开目录保留无损gzip及完整原长度/SHA，未重复放入可解压恢复的2.8MB文本。MANIFEST_RAW承诺原完整目录，MANIFEST承诺当前公开目录，二者不互换。原README、协议、清单均没有为改变时态而覆写。

该组件只评价均匀概率、有理β及整数M/δ的有界参数判据。有限ABI差分与源层整数证明，不等于全输入机器精化。真实模型值域、p、浮点β覆盖、h参数、Reset、收益与正式MCP接入由外层继续验证；新模型、solver、候选及生产改动均为0。
