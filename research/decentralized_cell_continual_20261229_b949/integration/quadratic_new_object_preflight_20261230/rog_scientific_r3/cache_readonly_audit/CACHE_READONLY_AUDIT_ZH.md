# r3 缓存身份拒绝的只读来源审计

## 已由原件确定的事实

本审计没有导入模型，没有计算新前向、拟合、验证或测试指标。r3 唯一科学终态保持为 100 次 seed 2941 train-hidden 前向、0 次 quadratic fit、其余三个 seed 尚未进入科学 preflight；完整原件在父提交 72409585357f6f2426b39a859c88c0fbb643117b。

本次通过正式 H 只读作业 1a2ca946772-13a23-1a96 对已停止的 r3 output 作有界完整枚举：56 个文件，共 2084399 B。12 个 NPZ 都是四种子的原 windows、ridge_readout、ridge_statistics；读取了它们的 NPY 头，没有反序列化数值数组。目录没有隐藏层缓存文件。原 56d 提交的 MANIFEST.json 与 RESULTS.json 已按原 bytes/SHA/Git blob 恢复并核验；原 manifest 的 89 个保留文件中也没有隐藏层缓存数组。

原 cache_hidden 函数把每次 hidden 和 labels 放在进程内 list，返回给后续统计/读出；原训练交付只保存统计、读出、checkpoint、窗口和指标。r3 在该 list 完成后直接被 exact cache 门拒绝，未保存该 list。以上是具体已交付/已观察命名空间的事实，不是对所有外部存储的无界不存在声明。

因此，两次隐藏层原数组均不能在现有交付物中逐元素比较。不能从不同 SHA256 推断绝对误差、相对误差、ULP、首个不同元素，也不能把旧充分统计还原成唯一有序训练隐藏层。

## 摘要实际计算对象

原训练和 r3 replay 使用同一个 SHA256 为 6488f7c285e2e64b54a862a4570d083148da3d24550d942f7b7d5028f754629a 的 run_text_comparison.py：

1. 对原 100 个批次按 zip(x,y) 顺序，调用原 model 的 return_logits=False；每次 x/y 是 8×64。
2. model.eval()、torch.no_grad()；hidden.detach().cpu().numpy().reshape(-1,32).copy()，标签 y.reshape(-1).copy()。
3. array_digest 对 hidden、labels 各依次加入 compact JSON 的 dtype/shape 和 ascontiguousarray 后的 C 顺序原字节。
4. 每个 batch 得到 32 字节摘要，再按原批顺序串联这些摘要送入最终 SHA256。

该摘要不是 ZIP/NPZ 压缩字节或 JSON artifact 文件的摘要；不能归咎于 NPZ 时间戳/压缩器变化。训练和 replay 的代码、批次顺序、来源窗口流均有相同身份。旧和新 forward_calls=100、target_bytes=51200、cache_bytes=6963200、feature_dtype 字段=float32，仅 cache_sha256 不同。

注意：旧 cache_hidden 的 feature_dtype 是代码内固定报告字段，不单独等同于每批实测 dtype。原状态哈希包含权重 dtype/shape，r3 也检查默认 tensor dtype=float32；模型源码明确维持 float32 状态。新诊断仍应逐批实际记录 dtype/shape，避免把常量自报当独立运行证据。

## 模型与环境

两条路径均使用 width32、layers2、vocab256、parallel scan 的相同 HCSNLanguageModel/config；严格加载同一原 checkpoint。旧和新状态摘要均为 c76ac6a55f54fae3793122f5b318ec8b5ac0f6eb8c0fa659916782a697e499b2；r3 完成 train forward 后再次相等，无梯度。窗口 x/y 为 int64 [100,8,64]，原输入/目标顺序摘要 a93989c64e4f9ba6e122a6748496852f858936aabf433521a2ea78fb66af1024 相等。每窗口不传上一窗口状态。读取模型源码未发现 forward 中的随机采样、dropout、未加载的学习权重或外部状态回填。

| 项目 | 原训练原记录 | r3 原记录 |
|---|---|---|
| Python | 3.13.18 | 3.14.4 |
| Torch | 2.14.1+cpu | 2.14.1+cpu |
| NumPy | 2.4.6 | 2.4.6 |
| 平台 | Linux 6.6.159+ / glibc2.39 | Linux 7.0.0-48 / glibc2.43 |
| CPU / ATen 实际 capability | 未记录 | 本次科学未记录 ATen capability；NumPy pool 报 SkylakeX 不能替代它 |
| Torch/BLAS 库文件哈希、构建和编译器 | 未记录 | 新 venv 原 manifest 保留完整文件哈希；科学报告记录 NumPy build 与 threadpools |
| 线程 | config 与代码设置为2；无原实际 pool 回执 | 实际 Torch2、interop1、OpenBLAS2、affinity[0,1] |

PyTorch 2.14 官方 reproducibility 文档说明跨平台并不保证逐位重现；确定性配置限定具体环境，不提供跨平台字节相等保证。该原则与观察兼容，**不是本次已证明根因**。版本字符串相等也不等于原 wheel、共享库、CPU ISA 或编译配置身份相等。

官方参考：
- https://docs.pytorch.org/docs/2.14/notes/randomness.html
- https://docs.pytorch.org/docs/2.14/backends.html （实际 CPU capability 的公开读取 API）
- https://github.com/pytorch/pytorch/blob/main/aten/src/ATen/native/cpu/README.md （ATen dispatch 环境选项；不能用 main 文档代替已装 wheel 的实际能力资格）

## 已排除与仍未识别

已确认 source bytes、checkpoint bytes/state、原窗口流和同一摘要实现没有变；在这些已读路径中，没有发现可通过修正排列或序列化来闭合当前失败的缺陷。原拒绝仍有效。

尚不能定位到具体算子、浮点库或 CPU dispatch。模型确有 exp、expm1、sigmoid、rsqrt、线性投影和并行 affine scan 等浮点计算；源码中的残差标量也应记录 float.hex。可能差异必须通过实际保留的数组或新独立受控诊断测量，不能由这份静态审计定因。

要严格解释旧运行，仍缺少旧 hidden 字节，或可复现原摘要的旧解释器/实际二进制/CPU 能力环境。当前新环境重做版本字符串相同的安装不能自动补齐这一证据。不会更换原基准缓存、放宽 exact gate 或把 r3 改成成功。

后续仅提出新的、有限预算的 backend 诊断：保留每批原值，先复现 r3 摘要，再改变单一已验证的 ATen dispatch。它最多能定位当前两配置的差异；即使一个配置等于历史摘要，仍不单独证明历史运行用了该配置。该新对象尚未科学执行。

