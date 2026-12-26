# 两层付费观察的 HIA 机器码

[order.hia](order.hia) 对根动作停止、A、V 做带约束的贪心选择，随后只能停止或购买尚未取得的通道。A 的价格为 1、V 为 2，初始额度为 3。价格单位为 1/64。掩码的低两位恰等于累计价格。只接受有效声明、掩码 0 至 3 且余额与掩码和恰为 3 的状态，其他返回 255。否则返回 4 倍新掩码加本步动作码。动作平局的优先次序为停止、A、V。预算拥有者另外检查支付、授权和最新状态。这个纯函数既不鉴别请求来源，也不拥有持久化账本。

[接口](hia_order.py)把有限 logits 经最近偶数舍入转到带偏移的 23 位小数。可表示范围之外拒绝。最大动作与次大的间隔超过 2⁻²³ 时，两个数各自最多半个量化单位的误差不可能颠倒顺序。更小的间隔由实际比较检查，发现不一致即停止并报告，不把答案从浮点参考写回。二次动作的不可选列故意填最大无符号数，检验屏蔽是否正确。

使用 [Hepta 固定提交](https://github.com/TrillionniumFoundation/Hepta/tree/efc25976cddc127aca6ec763aea404a723adc7e1) 的汇编和直接机器码实现，输出 Linux x86-64 本地对象，交给 ld 链接。见[构建与检验程序](build_order.py)及[机器码记录](order_v1.json)。在 49,392 个边界输入和 65,536 个随机合法输入上均与独立参考一致。该批受检 Python 调用总计约 2.31 秒，纯 Python 参考约 0.85 秒。测试有并发负载，且包含参数校验与跨语言调用开销。没有由此得到训练或推理加速。

[逐路运行器](hia_live.py)用模型在当下的实际 logits 调用机器码，机器码选择动作，服务执行付费观察并交付四个文件。独立完整树仅供比对。71 号种子对照主模型与普通网络，核对最终路径、解码内容、费用和质量。这项执行核对沿用冻结的调参结果，不参与模型选择。

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
PYTHONPATH="$HEPTA" python3 build_order.py "$PRIVATE/order.so" "$PRIVATE/order.json"
PYTHONPATH=.. python3 live.py "$PRIVATE" tune "$SEAL" "$SHA" "$PRIVATE/tune_bytes.json"
PYTHONPATH=.. python3 hia_live.py "$PRIVATE" tune "$SEAL" "$SHA" "$PRIVATE/order.so" "$PRIVATE/order.json" "$PRIVATE/tune_hia.json"
```
