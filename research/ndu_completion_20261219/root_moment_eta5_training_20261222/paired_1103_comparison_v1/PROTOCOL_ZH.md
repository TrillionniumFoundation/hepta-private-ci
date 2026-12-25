# 1103 配对训练的固定末端比较

## 本批内容

新增一个118行薄脚本 compare_root_moment.py。实际模型、score_training、参数摘要、NPZ I/O 都复用已冻结候选；read/need/save 原样导入已冻92行 paired entry。没有新训练循环、优化器、采样器或通用 owner。只创建不可变 Git blobs、全文回读；未 import/AST、未解码 NPZ、未运行模型、H 或写 host/ref。

## 固定输入与三个端点

只在两次 fit 的实际 H 整数0、完整/持久/终态确认及双EOF后执行。Root 应填入真实 PAIR_RESULT、两份 MANIFEST、两份 fit RESULT，以及六个模型文件的 bytes/SHA，共11原件。模板保持 null；没有借历史mean成绩代替本次输入。

端点固定为：
- initial：mean_utility/1103_joint/initial_generator.npz 与 initial_actor.npz；
- mean600：mean_utility/1103_joint/generator.npz 与 actor.npz；
- moment600：root_moment_eta5/1103_joint/generator.npz 与 actor.npz。

原 pair 的完整 profile、两个完整600步、1200次闭合更新、源/输入首末通过与同runtime对象均须吻合。两份原始fit MANIFEST应恰含11个正常成功成员；本脚本逐一接合实际读取的成员与原清单。其余optimizer、日志和旧训练评分NPZ正文不重复读取，不能把本薄消费者称为再次完整审过所有原件。

两份RESULT须与PAIR_RESULT.runs逐字解析对象相等；seed/arm/600、模式、固定参数和buffers门均保留。所读checkpoint必须是原导出的完整F64库存；模型的18个参数SHA与原before/after记录相同，三端点mean/scale一致。保存的初始化来源于原实际paired fit，不使用7103 STEP600。

## 评分与输出

每端点直接调用一次原装饰为 @torch.no_grad 的 score_training，static=False，objective_mode=root_moment_eta5，使用完全相同的原1078训练NPZ。新Measured子类仅对真实super().objective调用计数；不替换树、law、reward或权重。模型设eval，评分后再次核参数摘要及grad全None。

原score_training先拼接逐行数组再取均值，末批54条不会被当作完整64条等权。每点保存 id、utility、quality、macs、route_mass、root_moment_eta5 六个字段。full-root M 就是1078个moment的均值，根CE只计算一次 -math.log(M)/5。

512训练prefix从这些同一数组切片，另存prefix512.npz，不增加一次模型评分。结果可报其均值moment；prefix512_CE明确为null，没有偷偷增加3次log。本次预算的3个log均属于1078全训练根。

三个全训练CE的差分别报告 mean600−initial、moment600−initial、moment600−mean600。它们是普通F64连续概率surrogate的in-domain数值，正负不作为物理接受门；passed仅说明固定诊断完整闭合。它们不等于物理q+，没有160bit外向误差界，不覆盖外部域或固定epsilon鲁棒集合。既有九门及原外部负结果不修改。

## 明确费用与失败

完整成功：3×1078=3234 context、3×17=51个objective batch、3×1078×320=1034880个显式moment exp元素、3个标量root log、0反向、0优化器更新、0额外采样。原模型的softmax/sigmoid/tanh仍存在，这个exp数并非全程序所有超越函数计数。

按原树形状的前向线性工作规划为2090561088 MAC，排除非线性、加载、复制、摘要和I/O；不能将它当作一条物理生成路径的MAC。六份评分NPZ的原数组payload合计381600 B，实际压缩bytes待运行。建议沿同CPU运行库，外H300s/2GiB/CPU200、程序work最多240s，由Root审定。

每个真实objective调用分别登记attempt/return与行数；只有已返回batch的显式moment exp数才精确记入。未返回的调用保留actual work unknown，不记0。完整端点才写入completed；失败保留首错、未启动端点、计数及已产生的部分文件。源、输入、runtime primary末次检查错误与首错分列。RESULT与MANIFEST按原save完整JSON字节写入/回读；最终save失败非零。

成功输出固定8件：initial/mean600/moment600各rows.npz和prefix512.npz，加RESULT.json与MANIFEST.json。仅对明示产生的文件建立清单，不扫描或读取工具控制侧件。新目录为 paired root 的 comparison_run_v1，必须不存在。

## 原输入路径的新证据

Root在本包准备期间已对以下两件执行targeted定位和file_info全SHA核验，报告均为单链接普通文件；本人没有执行host探针：
- /home/qian-qi/.cache/hepta-ndu-joint-282018167c22/study-v1/inputs/generator_1103.npz，63135 B，SHA256 f3b15862b52245dc0483b4d1f1ff4cc854903200dc81e76ae24290d84dc814b5；
- /home/qian-qi/.cache/hepta-ndu-joint-282018167c22/study-v1/inputs/actor_1103.npz，13456 B，SHA256 3bd5b97faaf6f344350d8eed2006311025500e91ba56836fee80904f73b58918。

train已知原字节恢复路径为 /home/qian-qi/.cache/ndu-digits-raw-recovered-282018167c22-v1/train.npz，211074 B / 912e9076b874cba4bf28ee19c6642eff317d40956fe85c5ef4f965dd9fd835f5。最终三输入目录由Root核同。后验评分只读固定train和实际paired导出的模型，不额外依赖旧初始目录永久存活。
