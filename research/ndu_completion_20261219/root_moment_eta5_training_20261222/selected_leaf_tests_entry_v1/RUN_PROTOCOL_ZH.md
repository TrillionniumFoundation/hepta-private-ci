# 固定十二项 selected-leaf 语义测试入口
状态：source-only。未执行 Python、AST、测试、H 或训练；实际 H/结果保持 null。
Root 负责正常 ref 发表、物化与唯一派发；原通过八例和本包十二例分开记录。
## 最小继承与新集合
父入口来自固定 e167b8595493fa045abe03a34f76531b1cc6248b 的 eight_tests_entry_v1/run_tests.py。
完整父字节与新源码双向文本重构：5 hunks，+40/−14；新入口 146 行。
bootstrap.py/recovered_runtime.py/RUNTIME.json/EPOCH_BINDINGS.json 全字节保留。
model.py/reference_model.py/selected_leaf.py/test_selected_leaf.py 均来自冻结 selected_leaf_v1，未修改数学或用例。
新运行目录 /home/qian-qi/.cache/ndu-selected-leaf-tests-282018167c22-v1/source_v1 恰放 9 payload 加 SOURCE_FREEZE，共 10 件 94175 B。
支持文稿、patch、REQUEST 和清单不可放进该闭合目录。输出 /home/qian-qi/.cache/ndu-selected-leaf-tests-282018167c22-v1/run_v1 必须不存在。
## 原物理运行库
命令仍使用恢复物理 venv/bin/python，-I -S -B；完整 argv 与 freeze SHA 见 REQUEST。
14 critical 前后各完整 SHA、自然 metadata 与显式链接链，复用原 Reader/bound_row。
每遍返回 499303248 B，两遍 998606496 B；保留 1024 opens/8192 read/2 GiB reservation/1 MiB chunk/512 MiB per-file 限制。
这不是新 703 extras、完整 installed 树或整个动态加载闭包资格。
EPOCH_BINDINGS 只记录未改历史谱系，不调用 epoch_facts，不声称本轮重读其五件历史输出。
CPU-only/NumPy/Torch 版本与 Python executable/prefix/version 必须对齐原 profile。
线程 2、interop 1、deterministic 与 FE_TONEAREST=0 保持；六个本地模块从已认证字节加载。
本地及 NumPy/Torch 入口路径受核，全部已加载字符串 __file__ 路径首末保存。
## 唯一十二例与费用
固定 SelectedLeafTests 的完整方法名必须与 REQUEST 十二名相等，按此顺序仅运行一次。
原 selected 测试的 __main__ 不会因导入而执行；薄入口显式接其同一全局账本与原 aggregate 期望。
23 次 selected_call＝10 次完成＋13 次指定错误；3 次 importance 单元、8 次 full reference、14 次 reverse API。
selected MAC attempted=13907008、returned=13902912；相差4096来自故意在 TI/image_refiner.2 返回前拒绝。
reference 已返回 MAC=10342912；合计线性 attempted=24249920、returned=24245824。
selected 与单元的目标 moment exp 元素共2050；reference 的目标 moment exp 元素3200。
这些数不包含 softmax/sigmoid/tanh 的底层实现费用，也不把 reverse API 数当 reverse MAC。
全例通过才要求上述总数精确相等且 reference/reverse/unit 均 returned；不是用期望值填写实际账。
无全枚举再抽叶：selected 例使用禁止 tree/objective 的真实模型子类；独立 reference 调用明确另记费。
原 full-support 所有320叶平均对照仅用于测试无偏数学恒等，不是高效训练路径。
模型向量容差 rtol=2e-10/atol=2e-11，独立标量 rtol=2e-11/atol=2e-12，默认路径要求 torch.equal。
原逻辑包含概率项、奖励项、固定成本经概率通路、proposal stop-gradient、同参数 1+3 batch 加权和全部参数梯度。
source-only 断言并非实测；它不证明全部 Torch/libm 正确舍入或训练质量保证。
## 首错、预算与收尾
沿用工作150s、最终170s、H180s、2GiB、CPU200；不扩大原运行框架。
SIGALRM 的 KeyboardInterrupt 子类穿过普通 unittest 异常；native不返 Python 时仍受 H180 硬上限。
普通用例失败保留失败/错误/跳过等记录；任何未满十二、skip、expectedFailure、unexpectedSuccess 均失败。
先保存全部 work 列表再汇总，finally 再取当前部分账；来源或收尾错误只追加 cleanup，不覆盖首错。
源首末成功20次/188350返回字节；单源≤65536，初始 freeze 读≤65537，其余已知长度加一 sentinel。
预留普通 source 读取最多 252419 B；critical Reader 仍独立原帽。
两个 work_snapshot 只聚合已存在 Python 整数/布尔和列表，不调用模型、AD 或额外 exp。
RESULT strict JSON≤4MiB，xb+fsync 后整件读回；MANIFEST 只一个 RESULT pin，固定构造≤512B。
目录必须恰有 RESULT/MANIFEST；stdout flush 后仍核170s。晚期错误/H非零不能由已写 passed 覆盖。
全部 stdout/stderr、真实整数 exit0、完整/持久/确认终态和双EOF由 Root 独立收取。
输出只证明本包合成语义资格，不等同新训练、端点、总体误差或旧模型 checkpoint 全谱系通过。
## 后继边界
本包不读取实际1078训练数据或任何checkpoint、不运行optimizer，也不重跑旧八例。
后继 selected-leaf fit 将另行冻结1103/600×64固定batch与独立叶采样流，保持原完整初末评分。
当前十二例实际尚未派发；不能提前把候选测试或节省MAC写成实际成功。
