# RN64 生成器与实际 HIA 片段独立静审

审阅身份：/root/methodology。仅源码/证明审查，0 oracle、Core、native、模型或训练；不将静审视作未来资格的通过回执。

已完整读 BUILD_HIA.py 16108 B / 5cc8fa85cc17da8da8d2fc459f600e6376d1df13b970bf063c6d4c8165e251b5；复核实际 PRIMITIVES.hia 25241 B / 1f860d095d12e050df001ce578345fd3e7c092b59a58dde47a283c4f559831b2 的函数表与乘法/进位片段。未运行 emitter。参考 ABI 对照读取旧 RN32 REFERENCE.py、CASES.py 与新 QUALIFY.py 20071 B / 4e706eddec19e3e5912f97a9025aa4e66528de80b761a96a8bc5beb62033a3f1 的 expected/observation/trace 接口；没有代替父代理对整个 qualifier 的审查。

未发现以下静态阻断：

- 四 partial product、cross、middle 的值域都在 u64；低 limb 位域互不重叠，hi 包含 middle 高 carry。
- high=(hi>=2^41) 正好判定 106-bit product 的第105位，d49/d50 给 53+3 guard 位，shift/jam 没有先做 RN。
- 加法 h>=l，故 select 构造的 checked 差也安全；同号和<2^57。inexact 对齐的异号抵消最多左移一次，深抵消只发生于精确路径。
- pack 指数前门覆盖有限输入的全部归一乘法指数 [−1125,3070]；最小次正规边界和 overflow 中点与 Fraction-lattice 参考一致。
- 所有 entry 先查 buffer 长度，只在计算完成后成功块写8字节；内部错误没有 output store。
- dot 采用“extent 优先、随后逐项第一个 mul/add 错误”合同，未预扫描后续 NaN。菜单特意保存第0项 overflow 与末项 NaN 的优先级例。

具体证明见 PROOF.zh.md。该结论依赖 HIA checked 整数/borrowed-buffer 语义符合其平台合同；有限 fixture 也不能外推为实际 BLAS、Torch 或159头算序等价。还没有任何新数值执行结果。
