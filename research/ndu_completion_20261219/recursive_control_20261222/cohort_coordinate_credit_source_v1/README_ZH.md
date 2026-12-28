# 随机 Done cohort 连续坐标反向传播源码

本目录保存完整候选、证明、测试设计、工作上界与独立 Root 源码审查。SOURCE_BUNDLE.json 为原 blob d3b8d0f61b2f3724c00ed0f393bcfea74ae1919d 的逐字副本：511755 B，SHA-256 8e1d0f39ee0492f2532de724831a8506a7ab823bae6317c50b9f58f82041514b。

新增 20 项 Rust 测试源码；尚未编译或执行。Root 完整阅读代码、测试与两份账户接口差异，完成 82 项静态接合；这些核对不是运行测试。

反向传播沿已完成的同一个私有 cohort、Done/Still 时钟和 EpisodeAccount 传递连续坐标余切。当前范围不含可学习联合律、自然多模态模型全链 Jacobian、参数部署或全局最优性。

下一次组合以 52 文件候选最终成功的 CAPTURE 为基准，保留其账户接口原字节，接合 valuation、graph pullback、real affine VJP 与本候选后再进入完整验证。详见 ROOT_SOURCE_REVIEW.json。
