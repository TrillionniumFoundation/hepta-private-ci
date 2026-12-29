# NDU 多模态生成研究：V26 实际增量

## 已核验

- Joint raw-gain R1 的独立因果读回完成：job 1a2bb666977-49c7-4c41，exit 0，214 项检查，两行中心反向均连接到实际 readout pullback，全部 6449 个原始归档成员核同。首次 OpenBLAS 失败及显式单线程恢复原件均保留。
- Active-mask fixed76 原生产任务 1a2bb691d08-49c7-4ca9 已 exit 0。完整 RESULT 322074 字节 / da3eb9a34bfa0f7591bb3482a1ca05418c42c846e5835a204f5b859ccb2ebdec 已完整读取并核 SHA。76 forward、32 reverse、152 candidate、64 candidate PB、30 readout PB，与固定矩阵一致；20 FD 全通过，最大绝对误差 6.504653679765648e-13；4 项 inactive-owner 字节不变检查通过。
- Active 原归档 142489808 字节 / a56e228bd68c1b235aa4131270c4ea24b578ed1d0078ce58470b9261347846da，生产方完整核验 12938 成员。独立 saved reader 尚未 START；其 START 元数据上传遇到传输错误，不能把生产方通过写成独立验收通过。
- 固定14次纯代数资格外层已实际执行一次，真实外部 exit 0：14 请求、10 普通返回、4 预期异常、75 原记录、198 关系检查。根独立核同全部148归档成员、CRC、SHA、EOF；完整852810字节归档与源包一并发布。此结果限于固定合成代数与接口关系。

## 并行开发和观察阻断

H2代理已保全 CAS0..29 的完整成功原件。CAS30 原 job 1a2bb76686d-49c7-4e88 后续正式观察报告 finalizing / outcome unknown / supervisor disappeared without confirmed terminal receipt；CAS31 未 START，未重发CAS30。完整代理原件保存并发布，不能填160分片或全局join通过。

五列VJP第一版为 source-only，独立peer发现 gain_columns.py 的包装器与内层重复绑定 retain，首次候选PB前会 TypeError；这是静态发现，没有发生资格运行。作者已另建最小 closure 修订，等待完整peer与新MF。原版完整source保留为被发现缺陷的版本。真实 active/gain forward→C0 continuation→联合反向桥接和固定资格外层继续实现。

## 目标与方法

J上升而某外部H下降，只否定这个J自动保护这个H，不能单独否定NDU。固定外部偏好校准、显式质量保护要求、资源可行性和优化正确性分别讨论。四质量初始地板是可选规范，不能无声加入原问题。

统一Jacobian误差与整段余项用于事先步长保证；近似梯度可以先提出候选，再用独立完整终点区间证明这一实际更新的改善。相应推导见ENDPOINT_ACCEPTANCE_ROUTE_ZH.md。有限改善、值收敛、参数收敛和全局最优不能混称。

## 原始证据交付与后续

ROG完整118415690字节Joint归档已分成8个完整字节分片并逐片/整档核同；Git打包初次write-tree超时，保留全部原件。后续metadata-only准备作业受ROG观察通道故障影响，尚未确认成功，也尚未push这批大归档。当前通过GitHub连接器发布已完整取得的新实际、原失败及源码。任何停留在V25父提交的ROG准备commit必须先与新head核对并重建父关系，禁止force push。

原44项研究blocker账本继续保留。没有声称全部闭合、完成foundation模型训练、未见数据收益或连续运行20小时；没有创建定时续研任务。持续推进真实推导、源码修复、有限资格和完整结果验收。
