# 独立测前锁定版

主版为第 29 层第二次填写的 0.5B，加有量纲求解与 evidence.py 的主机构图约束。1B 版沿用相同逻辑位做复验。预先确定的两种消融依次关掉单位缩放、关联提示。另保留旧权重搭配现有程序的参考组。所有版本使用 batch.py，逐题不保留状态。仅主版参与资格判断。预登记后获知的独立合成组验收标准为两语言分别净分正、可解题作答率不低于 15%、应拒题无误答。主指标仍按原方案。未看题目和参考，接下来在本提交冻结后单独读取题面。

第一轮用 713 个词形与 512 个控制字填充空白区。[首版](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/67627c62ed6479205e5d363593dedfabd687d277)在 33 道自写调试题中 26 个结果符合预期，5 个多余弃答、2 个数值错误。第二轮增加 28 个词形，修正剩余容量状态下的两种方向。新旧位图恰好相差 84 行中的 1,004 个符号。两档的 F32 变化相对第一版分别有 2,457,600 和 3,839,993 个数，其他未变的位仍可有约 0.094 分数漂移。两次都跑了全部地址的匹配层投影，且在每个第 29 层地址和其余每个层号、源组合的一条探针跑完整稠密网络。结果见 GRAFT、REVISION、DENSE 与 DENSE2。所有位、残差、额外词形与控制字均先写进物理矩阵再回读。语义构图、词边界、证据门由 Python 实现，运算由双向方程器和 HIA 完成。词表解压与查询过程中没有直接运行 Transformer。

此前的 GSM8K 已作为开发集，不能再报告为独立留出。第二版在加证据检查前，1,319 题答对 33、错误 115、弃答 1,171，净分 −427。额外检查倍数、平均分配、时间基准、模糊来源、未知操作、分数物件和部分未绑定的关系后，答对 20、错误 21、弃答 1,278，净分 −64。与前次已公开的 −58 相比仍无净增益。自写调试题均符合预期，其中 7 道应拒。检查擅长拒绝，但对遗漏的关系没有完备性保证。前后两次观测分别见 DEVELOPMENT、GUARDED。重现未加检查的版本只需跳过 Planner.answer 内的 validate 调用。其他代码相同。

```sh
export OPENBLAS_NUM_THREADS=1
mkdir "$W/qlang" "$W/qlang2"
python3 -IB graft.py "$W"
OPENBLAS_NUM_THREADS=2 python3 -IB graft.py "$W" --dense
python3 -IB graft.py "$W" --correct
OPENBLAS_NUM_THREADS=2 python3 -IB graft.py "$W" --correct --dense
python3 -IB dev.py "$W"
sha256sum -c LOCK.sha256
python3 -IB batch.py "$W" "$QUESTIONS" "$NEW_OUT"
```

依赖联合权重工作目录、HIA 依赖与此前数位核，见 [方程器约定](../quantity_equations/README_ZH.md)。运行前先验证题面 SHA-256 与 SEAL.json 相同，输出目录须不存在。batch 在封存摘要生成前无参考文件入口。HIA 的数位核是单独的紧凑权重。第 29 层重写通过只读父模型叠加一个新张量完成，之前权重保留。
