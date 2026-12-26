# 宿主主动提供可见动作，Rust 原生在线更新

`host.py` 导出受信宿主可嵌入的 Observer。宿主独立确认用户与提供方的许可，在同一用途下给出匿名的本地用户编号、来源编号、许可代次、事件编号、61 位可见特征和第一个公开动作编号 0–26。等待也有编号。动作必须已经确定。回调没有网络和执行器，不读取其他进程、原文、密钥、推理过程或历史会话。默认没有许可。宿主仍需验证身份、用途及实际可训练范围。

从本目录运行 `bash run.sh`，脚本用本仓库锁定的三个 Rust 依赖中的神经元和类型库、Python 和 NumPy 复验。单独安装时可按 run.sh 中的 rustc 命令保留二进制。下面的示例中 schema_digest 是**宿主定义的固定编码规范**的 SHA-256，两个许可来自相互独立的授权结果。一个实例只对应一个用途和同一份特征、动作词典。

```python
from host import Observer

cell = Observer(binary, schema_digest)
try:
    cell.decide(user, source, generation, "user", user_grant)
    if user_grant:
        cell.decide(user, source, generation, "provider", provider_grant)
    if user_grant and provider_grant:
        proposal = cell.predict(user, source, generation, bits)
        cell.observe(user, source, generation, event_id, bits, visible_action)
        count, digest = cell.flush()
finally:
    cell.close()
```

任一方拒绝时调用一次对应的 decide 并结束该代次。示例仅在两次均同意时提交动作。已关闭的代次不能重开。双重许可仅由宿主管理，不能把不可信的事件发送方当成授权者。当前实现将窗口保存在进程内，上限 65,536 行。一个子进程在单一学习空间内重建两个候选动作头。学习合同代次固定为 1，参数摘要只标记权重内容。它没有产生持久发布代次，也不提供跨重启授权历史。

## 计算和复验

Rust 按来源建立 HeadTrainingRowV1，生成 HeadStatisticsV1 及精确合并的 Q48 矩阵。对零先验、含偏置的 4I 正则项，按 Cholesky 求解 62 维正规方程。把 27 项读出统一缩放，量化后分成 14 和 13 两个 CellHeadV1。每个头以相同的 61 位输入调用原生共享编码与打分。取两头合并后的第一大值，不执行提案。价值和不确定性行保持零。

两台主机均按归档顺序回放 15,607 个公开模拟任务块。每 128 条先对整批预测再提交本批标签，最后一批可更短。首批全部弃权，后续 15,479 条中命中 9,742 条，始终等待为 6,943 条。全部首选与 NumPy 独立浮点重训相同。122 次更新，15,607 次重复投递未增加行数。撤销一个账户的各来源许可后移除 244 条样本，512 个抽查输入中有 6 个首选改变，参数摘要与剩余数据逆序训练一致。实现初版在撤销一个账户时可能提前纳入其他账户尚未提交的数据。修订后先剔除所有暂存行，其他账户下次 flush 才计入，新增独立回归检查已通过。

公开轨迹按文件顺序，可能包含重复任务与后续账户信息。该实验检验**先预测后更新**、数值与删除一致性。真实第三方宿主授权、未来用户收益、独立终局回流、完整参数及多步工具执行仍待验证。
