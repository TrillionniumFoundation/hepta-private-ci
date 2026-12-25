# 固定 Omni checkpoint 与 Colab 实际资源

HeptaRuntime 已实际完成 Colab T4 的 plan、execute、collect；三个上游作业均真实退出 0，provider 成功，产物已取回，所持云运行时已释放。公开终态见 `COLAB_EXECUTION_SUMMARY.json`，原始运行时探针产物为 `COLAB_RESOURCE_RESULT.json`，893 B，SHA256 `2f263286b70f3cb5f815937e6d64540871f6ddc37171d73f04c1c098a8e2be3f`。完整含运行私有信息的工具回包另行保留。

实测设备 Tesla T4，compute capability 7.5，可用显存 15,527,116,800 B；Python 3.13.18、Torch 2.14.1+cu130、CUDA 13.0、Transformers 5.24.1。此次仅执行资源与包版本探针，没有 GPU 矩阵运算、模型下载、推理或训练。因此 CUDA 可见性不等于已经验证 checkpoint 运行兼容。

Hugging Face checkpoint 固定为 `lijiang/Omni-Diffusion` revision `2233ee1ae2aa2b63e00466197afdeea0ca9e0901`。原公开 API 元数据为 `HF_CHECKPOINT_METADATA.json`；四份 BF16 权重共 16,075,818,230 B，8,037,762,367 个参数。仅权重已超过这次可用显存，还不包含激活、采样缓存与媒体解码器。该配置的代码声明 Transformers 4.51.3，与当前云环境不同。实际加载必须另行固定兼容依赖与低位加载或卸载策略，并单独报告精度条件。

小型源码及配置已经按固定 revision 获取并核对身份；没有获取权重。GitHub `MiG-NJU/Omni-Diffusion` 固定 `c4f4625f84197a72d556ea00f10e5b2775524252` 的两个源码文件与此 checkpoint 不同，后续以 checkpoint 自带版本逐项审阅，不能把 GitHub 默认代码直接代入。当前结论是资源通路可用及实际接入约束已确认，并非真实全模态模型的 NDU 实验已完成。
