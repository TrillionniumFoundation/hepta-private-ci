"""Check visual equality of controlled Calc outputs. Do not infer a unique name or authority.

使用方法
    python3 -B glyph_match_probe.py > probes.json
    python3 -B glyph_match_trial.py /path/to/check > trial.json
    python3 -B glyph_match_verify.py probes.json trial.json

同级目录 visible_calc_lab 和 booking_desk_lab 提供已固定的排版与导出器。也可把这些源码放在
同一目录。在独立组输入目录中仅核验 booking_next_memory.jsonl，解析此前成功的 10 项。
另 4 个自制项目取自原先已接受的自制提案。不存在用票据填写缺失字段的路径。

在应用中调用 check_candidate(observed_pdf, records)。records 为按顺序排列的 1 到 10 行。
每行包含 tx、domain、venue、date、time、people、rooms、nights。输入须遵守原格式检查。
该接口按同模板导出候选，和给定的内部单页 Calc PDF 比对。只处理受控本地文件。
compare 使用公开的版式几何、页面尺寸和 MuPDF 在 144、216、432 dpi 生成的灰度读数。
每档采用逐位置精确相等判据。只在三档整页差异像素数全部为零时返回 pixel_equal=True。
未读取 PDF 文字层、标签或工作簿内部数据来裁决候选。没有图像编辑、纠偏或模糊阈值。
此函数返回可见一致性证据，不发放许可，不生成订单，不触发任何下游动作。

证据边界
    两侧各自用独立的 Calc 进程创建 ODS 和打印 PDF。两个打印器依赖同一安装、字体和版式，
    并共用同一灰度渲染器。正对照源自同一组已知输入，非第三方观测。观察端无法读取
    候选以外的答案。原文差异、合法性和组名仅在控制实验中分层统计，不参与像素匹配。
    这只能测试同模板重复打印和特定差异的可见性，不是 OCR、未知布局阅读或场地身份验证。

    设 R(x) 为三个分辨率按位置组成的灰度读数。若两个不同输入 x、y 满足 R(x)=R(y)，
    则任何只读 R 的方法对这两个来源看到完全相同的输入，无法同时保证对两者都判对。
    候选内唯一还要求真实来源一定在列表中。缺少这一条件时，唯一匹配仍可能是错的。
    合法的七字段格式不能排除同形名称。生产授权仍需外部可信的结构化场地标识和票据。

回放观察
    30 对设计对照中，2 对完全相同，24 对取值不同且格式合法，另 4 对故意超出格式。
    24 对中的 8 对在三档整行比较中均无法区分。将这 8 对在观察后单独排成两页，
    三档整页仍无差异。这是事后复验，不是新盲测，也不能用比例估计人群错误率。
    其中有些差异只是规范等价字符，不一定代表不同商户。高位汉字和长尾变化的零差异，
    与缺字替代或打印裁切相符，单凭灰度不能确定渲染器内部原因。服务名称在受限的两种
    合法取值间可区分，但形似合法英文的非枚举字符串应在格式层直接拒绝。

    单行测试含四种不同编码的 Astra Vale。把拉丁 A 或 e 换为同形的西里尔字母，
    全页仍相同。第五个可见不同的名称不匹配。若列表仅有错误同形与该异形，
    会得到唯一但错误的候选。新环境的字体和渲染版本可能改变这些结果。
"""
from pathlib import Path
import fitz
import numpy as np

RESOLUTIONS=(144,216,432)


def require(value,reason):
    if not value:
        raise ValueError(reason)


def gray(page,dpi):
    pix=page.get_pixmap(dpi=dpi,colorspace=fitz.csGRAY,alpha=False,annots=True)
    require(pix.n==1 and pix.stride==pix.width,'grayscale')
    a=np.frombuffer(pix.samples_mv,dtype=np.uint8).reshape((pix.height,pix.width))
    a.setflags(write=False)
    return pix,a


def compare(observed_pdf,candidate_pdf,grid):
    """Read unmodified whole-page samples. Return difference counts only, never an authorization."""
    reports=[]
    with fitz.open(Path(observed_pdf)) as left,fitz.open(Path(candidate_pdf)) as right:
        require(len(left)==len(right)==1 and left.is_pdf and right.is_pdf,'single PDF page')
        l,r=left[0],right[0]
        for p in (l,r):
            require(abs(p.rect.width-grid['width'])<0.1 and abs(p.rect.height-grid['height'])<0.1,'paper')
        cells=grid['cells']
        require(2<=len(cells)<=11 and all(len(row)==8 for row in cells),'fixed grid')
        for dpi in RESOLUTIONS:
            pl,a=gray(l,dpi)
            pr,b=gray(r,dpi)
            require(a.shape==b.shape,'page size')
            def count(box):
                x0,y0,x1,y1=[int(round(v*dpi/72)) for v in box]
                require(0<=x0<x1<=pl.width and 0<=y0<y1<=pl.height,'out of bounds')
                return int(np.count_nonzero(a[y0:y1,x0:x1]!=b[y0:y1,x0:x1]))
            diffs=[[count(cell) for cell in row] for row in cells]
            total=int(np.count_nonzero(a!=b))
            outside=total-sum(sum(row) for row in diffs)
            require(outside>=0,'overlapping regions')
            reports.append(dict(dpi=dpi,page_differences=total,other_differences=outside,
                                header=diffs[0],body=diffs[1:]))
            del a,b,pl,pr
    return dict(pixel_equal=all(r['page_differences']==0 for r in reports),counts=reports)


def check_candidate(observed_pdf,records):
    """Candidate records contain tx and seven booking fields. No inferred or filled-in slots."""
    from glyph_match_export import candidate,layout_for
    with candidate(records) as pdf:
        return compare(observed_pdf,pdf,layout_for(1+len(records)))
