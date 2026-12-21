# Canonical完整概率分布诊断

complete_diagnostics.py在独立模型图上使用与selected相同的exp(log_softmax)，展开STOP／T／TI／I／IT共320历史。它只用于资格及初末诊断，正式更新仍仅调用被抽中的路径。当前仅完成源码、AST和另一代理全文静态审阅，尚未执行Torch资格或训练。

对固定初始token i和T后token j，TI的图像refiner输入为(h, onehot(j), image0)，不依赖i。因此每输入只算10个TI图像，再沿i复制，概率权重和live导数保留；T后actor仍依赖pt(i)，保留全部100个(i,j)。两次image_refiner各10行、两次text_refiner各10行，加draft及120个actor，实际诊断前向量为5792+20×3200+20×4928+120×288=202912 MAC／input。没有把此诊断成本算作selected更新成本或完整训练FLOPs。

π保留随机actor和token；g仅将actor改为同一概率向量的首argmax，token仍随机。返回两者逐输入utility／quality／MAC／五路线质量、完整320质量、H=Pπ(A_g)、H=E_g W、TV的事件形式及L1形式，以及L=Jπ+1.04208H−1.04208。显式STOP属于actor概率乘积；两个refiner用完的强制终止没有额外因子。结构性greedy支持单独构造并与greedy质量正支持核对，合法历史下溢直接失败。

targets在完整公共状态、actor分布及历史质量形成后才进入终端评分。全部随机叶必须正且有限，生成图像logit在sigmoid之前检查有限性。H／TV的两种表达和逐输入比较L≤Jg按明示F64容差核对；不裁剪数值、不把数值下界称为统计置信区间。完整支持上的actor间距、confidence排序间距返回供资格，局部导数仍要求支持固定。

Work的调用与尝试记录都标注complete_law_diagnostic_forward；actual_training_forward_macs为与训练诊断调用方兼容的别名，actual_diagnostic_forward_macs给出相同实测调用总数，不代表optimizer更新。异常附带已完成及尝试的Work，未运行的调用不会凭计划补齐。资格须用另一实例与旧softmax树及forced selected历史做三方值／全部18张量梯度对照；静态审阅不替代该门。
