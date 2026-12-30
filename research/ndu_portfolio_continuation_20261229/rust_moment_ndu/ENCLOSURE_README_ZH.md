# 标量 NDU 完整数值区间：实际资格

本阶段新增独立的标量外向区间入口，包围真实有限 NDU 方程及其根，并给已有点值返回完整数值误差上界。88个 Rust 测试通过；64个有限 law、128行 solve/fixed-anchor 输出，256个精确有理数矩检查和64个100位 Decimal 根对照全部通过。原点求解接口的历史输出与缺少完整误差界的字段不被改写。

## 数值方法与保证条件

基础 F64 运算逐次外向舍入。均值和方差以有限 law 的真实概率计算并与合法区间求交；收缩率采用保守上界。logcosh 独立使用32项cosh正级数和256项atanh正级数，附显式尾项界，避免依赖点求解器的exp/ln/powi精度。平方根依赖Rust文档的正确舍入契约。参数重新通过 range V2 的有效性门，并限制M≤4。

对锚点u给出真实残差区间，并用H逆的Lipschitz上界将残差转成根误差上界，再与真实不变域求交。累计工作数包括点计算与区间计算；work budget/deadline超出会返回失败。ENCLOSURE_THEORY_ZH.md 和 ENCLOSURE_PROTOCOL_V1.md 给出所有范围与独立对照定义。冻结源1257035aad44c73f5dfdc6576647076db276f0a3fb491042539daad53123ed42。

这处理的是固定有限模型数值计算误差；模型、统计估计、encoder抽象和离散化误差须另外加入。它不是整个Rust工具链或CPU的形式化验证。

## 原始缓存失败与后续通过

[首轮失败回执](actual_enclosure_v1/gates_v1/FINAL_GATE_RECEIPT.json)保留just-test实际编译exit101。示例找不到已存在且无cfg限制的顶层导出，科学资格、fix和probe build尚未开始；所有99个源/依赖未变。

[只读共享target诊断](actual_enclosure_v1/gates_v1/SHARED_TARGET_DIAGNOSTIC.json)保留旧构建产物的关联。后续仅切换到独立candidate target，未修改冻结科学源、未清理共享target、未重跑range科学实验。[第二轮最终回执](actual_enclosure_v1/gates_v2/FINAL_GATE_RECEIPT.json)记录四个子阶段全退出0，测试不会因fix再重复一次，实际科学资格仅执行一次。

[实际小摘要](actual_enclosure_v1/gates_v2/QUALIFICATION_SUMMARY.json)对应原QUALIFICATION SHA112ff76ae12f39f25635aa885734587da192dac070abfede501e607fff063af6。所有预声明区间、残差、根包围、完整误差、收缩与累计工作检查通过；solve子集的最大返回误差上界1.32704305e−13。固定anchor子集故意包含距离根较远的值，因此不能把全128行的最大anchor误差当成点求解器精度。科学耗时1.747569秒，0训练。

## 发布与原件

本包接在range和stationary point之后，lib从冻结的stationary版本扩展enclosure导出；保留已有range/point模块。共享target失败、独立target通过及全部资格原件身份分开记录。大输入/完整报告保留ROG，原RUST_OUTPUT和小摘要随包；manifest给出全部未复制原件的精确路径、字节与SHA。二进制/target不复制进Git。
