# 事前冻结的小规模验证协议

本文件与 model.py、qualify.py、THEOREM_ZH.md 在首次数值执行前一并推送。
不重复 first_passage_reset 的13点/Volterra面板，仅验证 x0/a/h 新接线。
失败时保留原始结果，修复另立执行身份。

## 固定观察及判据

输入顺序 (x0,a,mu,sigma,h,T)，实现域见 THEOREM §4。
输出 m,j 及二者对六参数的完整 Jacobian，共14个标量。

1. 六点：
   (.4,.8,-.4,.8,.2,1.7)、(1.1,.6,0,.9,.15,2.2)、
   (.6,1.1,.4,.7,.3,2.6)、(.25,.5,-.6,1,.1,3)、
   (1.25,1.25,.6,.6,.5,.2)、(.7,.9,-.2,.8,.4,.2)。
   每点80位区间与100位 erfc 独立有限和/数值微分六参数对照。
   全部14分量须在记录区间、满足返回误差上界，精度门1e-12。
2. 切换中心(.4,.6,-.3,.8,.25,1)，T=4h。
   中心及 T=1±1e-4、1±1e-8 五点；中心用独立 mp.diff 检查全部导数。
   两侧全部14输出趋近中心：1e-8偏移差<=2e-5，
   且不大于1e-4偏移最大差的 .01+1e-12。
   C1定理由正gap平坦性证明，此处只作数值检查。
   精确十进制 T=1±1e-30 的活动项数须为4/5，避免binary64 cutoff误判。
3. 单次两等待卷积：x0=.4,a=.8,mu=-.4,sigma=.8,h=.2,T=1.7。
   在 active 总时间 T-h 积分 f_x0*F_a 和 f_x0*f_a，
   与 F/f(x0+a,T-h) 对照。40/60位各2积分，
   公式差与精度改变均<=1e-28；mp.quad误差估计不是严格界。
4. 尺度控制：(.6,.8,-.3,.8,.2,1.7)及其空间四参数乘1.1。
   m,j区间相交，返回值差<=两个误差上界和；Euler零方向区间含0。
   不声称其余四坐标可辨识。
5. 三个机制/精度负对照：
   样本1错误绑定x0/a的导数 m_x0+m_a 与真正m_x0相差>1e-3；
   样本1错改h=.4时m相差>1e-3；
   样本2人为1层Mills分数须 precision_not_met。
   若预选点的1层也足够精确，记失败，不后选样本。
6. T<h的第六点中a/h的四个导数精确为0；T=0全部输出/导数精确为0。
7. 复数数组（含零虚部）、NaN/Inf/bool、错形状，
   x0/a/h/sigma非正、负T、超实现域、非法tolerance/depth稳定ValueError，
   且不消耗interval_terms。
8. age限制例 a=.8,mu=-.4,sigma=.8,age=.7,未来t=.3：
   条件残余CDF与错误新鲜F(a,.3)差>1e-3。
   这是独立公式对照，不把接口扩大到任意age分布。

## 预算、发布和执行

interval_terms<=600，reference_terms<=15000，quadrature_nodes<=20000；
另计CDF endpoint/Taylor/continued-fraction操作。程序120秒，外部监督180秒，线程1。
只运行一次资格入口，不做重复计时或性能基准。构建/语法检查不执行模型。

优先 HeptaRuntime Colab CPU。request-id：
hcsn-first-passage-refractory-20261230-colab-v1；
profile public-ml-600s-work1g-art32m-v1。
冻结源后先与root协调，再fresh plan；execute后必须collect并确认释放。
无ready或连接不可用时明确记录ROG或本地CPU fallback，不掩盖provider。
本地身份 hcsn-first-passage-refractory-20261230-local-v1，
ROG身份 hcsn-first-passage-refractory-20261230-rog-v1。
归档实际provider、执行源commit、SHA256、环境、所有原始结果、stdout、
操作数与墙钟时间；已有执行不得盲重启。

唯一仓库执行依赖为旧 model.py，SHA256
1790ab7b763d6b97ac48148719cec9d4676778426faf08633a7da7a736f93715，
import前校验。依赖numpy和mpmath，不重跑旧资格或训练、不需要GPU。
