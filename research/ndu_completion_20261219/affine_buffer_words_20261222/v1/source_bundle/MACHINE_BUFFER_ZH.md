# Buffer 机器片：条件范围
SOURCE ONLY；未decode/import/AST/SMT/Native/H。旧leaf/d3/image全部不改。
两函数各923B；完整边界与删除唯一backedge后的DAG门保留，模型用(turn,PC)而非仅PC。
新增仅实际0fb600/8810、48 0f af c1和48 25 imm32；byte site/IMUL inventory严格绑定。
MOVZX EAX必须零扩展完整RAX；byte store仅DL低8位。IMUL的CF按signed截断，ZF任意。
CL count mask、count0 flags、UD2/RET、返回地址和callee-saved沿已审leaf语义。
header真实frame槽的k!=turns和第9回边cutoff都是待证违反条件，不加入假设。
reference/machine共享同一外部caller Array：buffer用P+index，返回表用result_base+i。
argument表仍只读，P/L在0/8，offset在16，W在32；padding任意。
每次byte检查独立bounds和权限，readbuf不能写。abort保留此前实际前缀。
private stack仍用原字节字典/word cache；全Array比较是caller所有权投影，不承诺私有scratch不变。
非空P/L需live、P!=0、P+L不回绕；空buffer首byte前abort，P可任意。
参数、返回表、stack、完整text四范围非回绕且两两分离；非空buffer与四者分离。
text在执行期间不可变；这些是未实测caller/loader前提，不是文件SHA能证明的事实。
decoded<=256，machine<=4096 steps/128 popped states，每函数backedge<=8、stack4096B。
byte_loads/stores、result_stores、imul_steps、header_observations是模型路径展开计数，不是硬件费用。
真实查询、完整失败保存和资格入口下一片交付；当前execution_ready=false。
