# 静态审阅记录

## 结论

该候选使用新的准入层和实际修复 head 身份，保留原 interval kernel、原运行预算及三个角色的完整科学菜单。这里只完成源码审阅、静态编辑、字节身份核对和执行包准备；没有执行、import、AST/compile 或验证新严格数值。当前严格下界保持旧证书，不将 producer 的数值改善提前称为严格改善。

## 源码差分范围

原 certify_heads.py 的 27 个顶层函数中，22 个函数正文逐字相同；逐函数原/新 SHA256 和 Git 字节身份见 FUNCTION_BLOCK_IDENTITIES.json。保留的函数包括 catalogue、Fraction/IEEE 字解码、nearest_cell、projected115、domain90、read_pin、save、work、limits 及区间 difference/ordering。原 kernel 文件另由完整 pin 保持原样。

原 admit 改名 admit_original_history，只验证原正常历史、原完整 27 件菜单和旧 A2/B2/C15 记录，移除它对新 roles 的旧式准入断言。新增 admit 承担全部 repaired-family admission。selected_parameters 只更换来源/角色/局部 trial 等式，其精确 lift、RNE、最终投影及 72×5 affine 计算正文保持原式。assess_role 仅将保存的 numeric 对照查询改为按已验证角色取记录，kernel 调用及 32/24 质量判据不改。

compare_results 将初始下界升级到已经接受的旧 strict 证书，仍保留 ancestral references 和原上界。main 增加独立 input index、自身 INPUT 字节绑定、完整 family/provenance 输出、新 namespace 与完整 provenance 计数门。新 Python 源码没有 __future__。SOURCE.diff 是全部精确差分，不是摘要补丁。

## 容易混淆的边界逐项核对

1. 新 head 3/21 均来自 repair_v1 HEADS；旧 head 1/14 仅是两条修复链的完整 F32 起点。字节 SHA、整个 HEADS、offset、lift_record_index 和 STRICT_FOLLOWUP 三角色都相互绑定。
2. A/B 的族是 seed+原 mean13+新 mean21；C 的族是 seed+原 NDU13+新 NDU21。完整 69 件保留并不允许 C 跨取 mean 族。max 使用保存的二进制浮点数所代表的精确 Fraction 排序，次序仍为原 seed、原端点、新 trial，因此并列保留顺序与 producer 相同。
3. 新 A/B 可取到不是最终 carried point 的 trial；实际 head3 是 mean 第0轮第3个 trial，选角并不被错误限制为 carry。C 为 NDU 第0轮第0个 trial（新 head21）。
4. 42 个 exact local parameter trial 关系全部核对；仅三个最终角色使用原严格非线性 kernel。将 provenance 成功解释为整条参数路径或所有 69 个候选严格可行都不成立。
5. QP 的 success/status 仅作为原样记录。六个 raw corrections、fallback 和固定七步菜单核对，没有证明 SLSQP 的最小范数全局最优，也没有用线性预测替代原 32/24 约束。
6. 原 AUX_EXPECTED 保持相同。selected_endpoint_coefficients=270 的语义现在是被选定局部修复等式，公式见合同；新增 PROVENANCE_EXPECTED 独立列出确定的有限 metadata 工作，不改任何 kernel 计数或精度。
7. 相同 A/B 仍做两次独立 head_bounds。三 profile 独立保存全部结果；仅 eligible_exact_real_head 可进入下界 max。
8. current_strict_result 的最新 lower、upper、profile 次序和 ROOT normal 逐项关联。新代码保留旧证书整个 profile 对象，不会退回较早约 0.6269 的主 NDU 下界。
9. 逐源码检查新请求没有 HOME 覆盖；stdin 仍最多 16,384 B，每个 pinned 文件仍最多 1,048,576 B。实际 49-pin index 单独读取正是为了不提高 stdin cap。
10. 源码只能导入原已绑定 interval kernel 与 stdlib，未增加原项目、Torch、NumPy、SciPy、H、cloud、subprocess 或 solver 执行。新核验的实际调用由 ROOT 独占。

## 静态验证的证据与限制

metadata 工具 e86fb4 正常 exit 0，核对全部 49 个外部 inputs 加自身 source/index 共 51 个完整 SHA256/Git pins、原 27 输入逐项相同、kernel/AUX 菜单相同、修复 11 件总量 2,051,100 B 以及输出 namespace 尚不存在。SOURCE.diff 经两个完整文本块读取并按完整 SHA 核验；原新 source 内容按字节回读，未作 Python 执行。

STATIC_PREFLIGHT.json 保存具体本地核验身份；其正常终态只代表 metadata，不代表 producer science 或严格证明。源码静态审阅也不能替代实际运行。若 ROOT 首次运行失败，保留原 source/input/终态和输出，再依据具体失败另行 version，不偷改已冻结包或预算。

PREPARATION_HISTORY.json 记录本轮正文读取截断、尚未可取的实际 immutable Git blobs、未 dispatch 的 metadata 请求和 V8 文本装配错误；它们都没有启动本包科学。已有修复 producer 和旧 strict 正常证据、Torch v2/v3 未知历史及其他失败原件均未被本包修改。
