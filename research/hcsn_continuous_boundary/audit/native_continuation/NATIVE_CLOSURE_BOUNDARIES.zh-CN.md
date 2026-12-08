# 本轮原生闭合的精确边界

本轮新增的HCSNQ001是固定166参数、8cell、40active/8age的CPU f64模型族。它具有真正的typed decoder、完整概率律推理、实际训练权重导出、原owner内容链以及只读host consumer。测试通过只证明各自明确的范围。

| 接点 | 本轮完成 | 下一项需要的实际证据 |
|---|---|---|
| 解析场与动态状态 | 原生实现与独立NumPy逐步对齐；真实checkpoint对Torch预测对齐 | 更大空间/时间分辨率及其他任务的误差与成本，而不是继续重复同一个golden |
| PFT条件编译 | 真实166参数teacher轨迹编译、SPD/metric-dual/retention证书、原Rust prepare/owner链 | 标签监督训练产物应带自己的真实求解/质量/来源证据；不能把训练后自身生成的轨迹包装为“已经从标签解析学到全部隐藏边界” |
| 新consumer | 实际Memory Replay grant、test-signed publication、cold load/predict、撤回与错误候选拒绝 | 来源授权的真实producer admission和当前owner publication，不能用测试key替代 |
| 守护进程入口 | 新API已编入完整Agentd并经真实owner fixture调用，输出DENY_ALL | 当前runtime协议和resident enum仍只显式分派原Terminal/PenPhase；本轮没有新增QVI网络请求/worker activation入口 |
| 模型规模 | HCSNQ001固定shape、布局、物理常数和六项profile pin | 64cell或其他拓扑必须有独立版本/布局/解码与数值资格，不能把同名payload静默改尺寸 |
| 连续时间 | 连续状态与边界消息；定步长Euler active-law、真实8格refractory FIFO | 与已有continuous-time interval/ZOH接口接合时，还须证明变步长及非整数age释放的合同；当前固定dt=.0125不能冒称任意步长精确流 |

可以复用现有runtime的owner identity、source revalidation、current-head、cancellation、resident handle与admission检查来新增后续QVI dispatch，但需要真正的协议分支、owner驱动测试和明确的来源授权。目前的只读consumer既没有跳过这些边界，也不宣称已经完成这个额外接点。

生产身份和科学质量是两个独立条件。原PFT内容gate核验字节和承诺的一致性，不能替代任务泛化或优化最优性证明；反过来，数值误差小、开发集准确率高，也不会自动生成有效的来源授权或激活权利。当前3seed标签监督VP结果已显示非BP全hidden可训练的有限可行性，但没有普遍优于同预算BP。上述边界应和已通过的原生gate一起报告。

## 完整crate环境门槛

原neuron完整199项通过；Agentd完整315通过、3项旧capture测试因硬编码/tmp触发用户quota失败、6原ignored。相关新QVI测试通过，但完整Agentd gate未绿。详见FINAL_NATIVE_GATE_SUMMARY与FULL_AFFECTED_CRATES_V1_RESULT；没有通过修改测试规则、权限或删除无关文件掩盖失败。

## 公开证据说明

本文引用的运行回执为公开副本：仅移除运行者目录前缀；命令参数、时间、退出码、测试结果及数值保持原义。原始文件SHA、公开副本SHA和每一处字节偏移替换记录见`PUBLIC_REDACTION_MAP.json`（在本证据目录根部）。所有生产/科学源码、权重、数值fixture及Git补丁保持原字节。历史V6档案中的源码与lock成员也保持原字节；档案内日志的目录前缀和归档owner/time元数据已规范化，因此公开档案SHA与原始档案SHA不同，二者均明确保留。`pft_adapter/FINAL_NATIVE_GATE_SUMMARY.json`中的evidence_sha256对应公开副本，original_evidence_sha256对应原回执。
