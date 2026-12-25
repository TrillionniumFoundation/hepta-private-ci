# 已保存完整 teacher logits 的身份核验

唯一只读执行 job 1a2999556a3-d253-4a69，权威状态 succeeded / exit 0。
九项身份检查全部通过：旧/当前 teacher hidden、标签、prompt、writable、
所选 logits、真实标签 logits，以及 FIELD 的原型与标签一致；三个源文件的前后哈希未变。

完整父 logits 为 F32[33,50304]，原始数组 6,640,128 字节，
raw SHA256 2308ecd07a0aa6c1ae334c72def1a37999fa12f8a92869f6c8c4ec7adf93028a。
它来自已经存在的 SHARED_PARENT，不是从 frozen bucket 反推。
完整 F64 dense 输出系数若全部显式存储需 13,280,256 字节，
远大于当前 33 个标量；本轮没有生成这些系数。

普通 F64 重算与当前压缩缓存的 partition 最大差为
1.7763568394002505e-15，frozen logmass 最大差为 2.4868995751603507e-14。
这些数只是特定求值顺序的诊断，不是对真实 exp/log 的严格误差包围。
逐列 F32 数组身份已经成立；后续可以直接定义完整缓存问题，
无需新增模型前向，但不能因此声称全部原生后端算术相同。

内部只读核验耗时 wall 0.09808363881893456 s、CPU 0.06688403500000001 s；
此窗口含文件哈希/载入与上述 F64 诊断，未含解释器导入和最终 JSON 写入。
模型调用、真实候选求解、新语料 tokenize、IID 面板数组读取均为 0。
只公开来源哈希与数组元信息，没有公开私有机器路径或复制完整 logits。

## 文稿版本与执行身份

SOURCE_MANIFEST.json 是此次 inventory 执行前的来源快照，保留不改。
其中主证明初版 SHA 53ad3257… 的全文另存 PROOF_SNAPSHOT.md。
其后独立审阅补充了 q 的有限正条件、lambda 非负/零分支、
式(8)零初始化以及高端乘子的向上存储条件；当前主证明 SHA d344cab2…。
这属于尚未发布文稿的条件澄清，未改 inventory 可执行源码、输入或结果。
新 dense 合成协议的 manifest 已绑定澄清后的主证明。
