# 当前安装的 HIA 与 NDU 集成边界

本记录对应一次实际安装契约取样，不代表所有 HIA 分支。完整 manifest 为 17,930 B，SHA-256 e9525cc95adda2b6a3600f56c1f710dad75708733dfd114104622cf754a68e53。

## 可用入口

当前 hia-direct x86_64 后端提供 54 个整数、布尔、资源与调用操作码；对象发射不调用外部汇编器，共享链接使用 GNU ld。当前清单不包含 f32/f64 运算码。frontend 解析、渲染与源码位置处理仍标为 hosted-python，不能把整个工具链称为已经自举。

现有 NDU 定点仿射梯度可以先实现精确的有符号 64×64→128 位乘积叶算子：低字为模 2^64 乘积，高字从无符号高字扣除两个符号修正。Q32×Q24 的原始乘积对应 Q56；源程序、机器码和独立参考必须分别验证。这是下一项具体实现工作，当前记录没有该叶算子的运行结果。

任务头连续 VJP 使用浮点区间与有限 erf 算法，当前整数能力清单不足以证明它已拥有原生 HIA 实现。外部调用接通也不能替代端到端性能测量。

## 实际读取

backend、core_language、cost_policy 的 hia_read 返回 accepted，随后核对了三个原 read-worker job 的完整 durable 日志与 artifact 全文。三个 job 均 H0。这些是文档读取任务：没有 emit、evaluate、adopt、模型推理或训练。

manifest 尾页的一次调用未按即时结果结构返回，初次读取处理失败；保留的后续完整读取与 whole SHA 足以核对内容，不补造遗失原响应。

## 成本与覆盖

清单中的外部模型 token、模型耗时和 discovery 耗时未知值保持 null；不能按零成本使用。现有独立后端 refinement 是受限整数 profile，不能覆盖新的浮点数学、一般资源或所有 foreign ABI。

Colab/Kaggle 当前可用性仍由各自实际发现结果决定。主机配置允许 job network 不等同于已成功建立云端 GPU 会话。
