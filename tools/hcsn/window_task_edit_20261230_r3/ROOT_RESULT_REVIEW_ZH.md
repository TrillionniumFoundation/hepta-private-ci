# 根节点保存结果独立算术复核

对应原始科学提交 [5373573ab37386da3967b650334ffb94bc0515f1](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/5373573ab37386da3967b650334ffb94bc0515f1)，独立复核身份为 3176f4df-0ffa-4a0e-aae1-44d4a53a0f09。源码只使用 Python 标准库，没有导入模型、guard、编辑器、NumPy、SciPy 或神经 oracle。

新增金融、模型、oracle、优化器及数据调用全部为0；本地保存数据算术耗时0.054409115秒。8组检查全部通过：

- 原科学ZIP、RESULTS与旧不利结果的SHA256身份。
- 直接解析实际NPY字节：候选与采用参数相同，其余19参数逐位不变。
- 声明归档文件的长度与哈希。
- 完整10次forward、49次oracle的开始/完成配对、计费及墙时。
- 49个已保存点的686个分量：返回误差确实覆盖保存的十进制区间，活动索引与精确输入一致。
- 以Fraction重建已存储目标残差和根参数误差。
- 四个已知控制任务的损失上界均严格小于旧损失下界；平均名义改善1.8676034966%。
- 原正向计数候选四个损失的增加下界均严格大于0，继续保留并拒绝。

本复核确认保存数据的算术和身份，不重新推导Gaussian/首达区间算法，不重新执行独立模型，不建立金融整链统一舍入界，也不声明未见输入的保持。原科学时间7.428秒与本次读取核验时间分别计账。

原ZIP SHA256：
b9977043ac7f0b3837b2df2e820f7a29494b4258c3b561834fd407d94fa0fc6d

原RESULTS SHA256：
32b171dc58d02588fa23ed5744d255e89e81572b074f21b2f2b6352a37f746f5

运行方式：

    python -B review_window_task.py --archive WINDOW_TASK_EDIT_V1.zip \
      --original-result ORIGINAL_WINDOW_RESULTS.json --output NEW_ROOT_REVIEW.json

原始旧RESULTS来自 free_boundary_renewal_network_20261230_r2 在190ee351的固定版本；该脚本不重写任一科学结果。
