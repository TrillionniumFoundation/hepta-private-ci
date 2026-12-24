# 固定 affine image 的 f1/f3 字缓冲区资格

状态是 SOURCE ONLY：本包只编写/逐字回读，未 import、AST、parser、SMT、Native、编译、模型、H 或 Git 执行。Root 审阅/发布后，才可派唯一新的正常请求。A/B/C 停写原件保持；SOURCE_BINDINGS.json 描述历史 Batch A partial 范围，QUALIFICATION_BINDINGS.json 供完整入口读取，不改旧文档或旧结果。

## 实际来源与执行闭包

入口 source/run_buffer_words.py 复用 Leaf R2 的 qualify_affine_leaves.py（19,058 B，SHA c8bb654a…）作为有限文件 IO，不调用其 main，不创建子进程或新 owner。Root 的既有实际 selection 固定 d3e2c901 compiler、现存 Z3 4.15.4 site/绑定/lib。只使用与已真实 affine 同一个 35,798 B flat image；六原始输入共 305,440 B。原 build.json 的 1,080 compiler 文件完整首末读取，每遍35,976,762 B；源码/七件继承输入/selection/六原件首末一致。已有 affine 28 例只能提供原件来源，不能代替这里的新义务。

新 freeze 包含全部 A/B/C/D 字节及入口自身，文件≤32、单件≤64 KiB；开始先完整读回后才按依赖顺序加载七个 buffer 模块。六件 Leaf 模块逐字复用，IO 是第七件继承文件。源码创建未调用 compile；入口将来 compile/exec 已 pin Python 字节，只属于 Root 可派发的资格阶段。

## 十个有限案例及真实查询

B01 核两个精确 body；B02 独立执行十四目标；B03 回读十四脚本和十四独立结果。B04 改副本 image 一字节须在原 SHA 门拒绝；B05 删除 loader 前提、B06 冒称 whole affine 均须被 receipt 拒绝。后三项不调用 solver。

B07–B10 各一次真实 SAT：反序 byte load；把 abort 前缀错误回滚；复制的 f1 Core 常量8改7；abort 翻转 result 字节。固定输入/内存字节在 QUALIFICATION_PLAN.json，预期由小端顺序和 abort 定义给出，不取 producer.passed 作真值。实际 image、源码和全域十四目标始终不改。这些 SAT 只说明指定错误 Python 模型可区分，不冒称真实机器反例。

完成时正好十 cases、十八次 Solver.check，其中六 SAT/十二 UNSAT/零 UNKNOWN。十四 main 为自由 u64 参数及显式合法分离 descriptor 条件；四个负例额外固定输入/地址只作用于负例。没有把小输入域移入 main。

每函数原五义务保留，再加回边/index 与独立八字节规格。正常 return 和 abort 的完整 Array 均比较；f3 越界前已写字节不丢。stdout passed 不单独构成通过，必须收全原件及实际 H0/双EOF/完整终态。

## 固定资源和完整费用

正常 H 为180 s、512 MiB、CPU100；main 十四查询与模型合用60 s，四负例合用20 s，外层复用160 s cooperative门且 stdout flush 后再查。没有增加时间或隐藏 Solver.check；超限/UNKNOWN 明确 incomplete，不自动换 key、重跑或跳案例。

每脚本与独立结果≤1 MiB。main 沿原 QueryFiles 总18 MiB门，完整28件；负例4×2件因每件1 MiB所以最多8 MiB；三metadata每件2 MiB。总输出≤32 MiB、64件帽；成功准确39件，最后两次完整 inventory 包括 RESULT 和 OUTPUT_MANIFEST。query 在实际 check 前保存；独立结果逐项对回 report。

原 Book 的 read reservation≤256 MiB，只计其自身的完整文件读。主证明两次 checker identity 各≤5 MiB；主前/后和负例后共三次 solver identity，每次 binding≤4 MiB、lib≤128 MiB，另有有限上界406 MiB（425,721,856 B）；bootstrap另预留19,059 B。原 helper 不返回这些 identity 的逐次实际字节计数，两类读取范围及 wall 时间分别保留，不把未计量写成零。

最多六次新 Core 与六次 machine 模型（两 main、四负例），总≤1,536 Core op 和24,576 machine step；另两份固定八byte规格。三次成功固定 binder 与一次坏 image 拒绝单列；不重放旧 leaf/F7/F8 solver。各模型/检查的 started、returned、elapsed、解码/byte/store/cutoff/index观察、query预留/实际写入与失败保留。

## 首错与恢复范围

新自有 qualification_run_v1 必须不存在。异常保留 first_error，proof/源首末核/关闭错误附入 cleanup。预 metadata deadline 失败仍尝试保存有界失败 RESULT，返回非零且不继续算法或最终 inventory；更晚失败由真实 H 非零保留，不能凭已写 RESULT.passed 宣称成功。

没有安装/切换 runtime、释放槽、修改模型、重放旧 Native/SMT/UNKNOWN 请求或公开准入。代码不可变、物理映射/有效寿命、独占与真实 ISA 仍是显式前提；f0 调用/借用/copy_range 和完整 affine 尚缺。Root 收当前 H实际0、完整持久终态与双EOF并核全部原件后，才可称本有限资格完成。
