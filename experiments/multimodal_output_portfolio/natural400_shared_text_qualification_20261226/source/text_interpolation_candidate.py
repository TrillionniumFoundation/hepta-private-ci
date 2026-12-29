"""Bounded exact-real proposal for one shared 94-class text position.

Source only: no model, bank, target read, NumPy, actual owner construction or
deployment. An external reader must authenticate the eight feature words and
label tables. The optional conversion check still does not prove BLAS outputs.
"""
from fractions import Fraction as Q
import math

ROWS, FEATURES, CLASSES = 8, 16, 94
MAX_ARITHMETIC, MAX_BITS = 65536, 65536

class CandidateFailure(ValueError):
    def __init__(self, message, details):
        super().__init__(message)
        self.details = details

class Work:
    def __init__(self, retain):
        if not callable(retain):
            raise TypeError("A complete stage retainer is required")
        self.retain = retain
        self.attempted = self.completed = 0
        self.operations = {"add":0,"sub":0,"mul":0,"div":0}
    def op(self, name, a, b):
        self.attempted += 1
        if self.attempted > MAX_ARITHMETIC:
            details = {"operation":name,"a":a,"b":b,"counts":self.counts(),
                       "operation_executed":False}
            self.retain("arithmetic_limit_before_operation",details)
            raise CandidateFailure("Fixed named arithmetic cap",details)
        if name == "add": value = a+b
        elif name == "sub": value = a-b
        elif name == "mul": value = a*b
        elif name == "div": value = a/b
        else: raise ValueError("Internal arithmetic operation")
        self.completed += 1
        self.operations[name] += 1
        if type(value) is not Q or max(abs(value.numerator).bit_length(),
                                      value.denominator.bit_length()) > MAX_BITS:
            details = {"operation":name,"a":a,"b":b,"returned":value,
                       "counts":self.counts(),"operation_executed":True}
            self.retain("arithmetic_domain_return_before_refusal",details)
            raise CandidateFailure("Post-operation rational bit cap",details)
        return value
    def dot(self,a,b):
        value=Q()
        for x,y in zip(a,b):
            value=self.op("add",value,self.op("mul",x,y))
        return value
    def counts(self):
        return {"attempted":self.attempted,"completed":self.completed,
                "by_operation":dict(self.operations),
                "scope":"Named rational arithmetic, not bigint internals, comparisons, conversion or storage"}

def inputs(feature_words,labels,position):
    if (type(feature_words) is not tuple or len(feature_words)!=ROWS
            or any(type(row) is not tuple or len(row)!=FEATURES for row in feature_words)):
        raise ValueError("Exactly eight ordered rows of sixteen canonical F64 words")
    if (type(labels) is not tuple or len(labels)!=ROWS
            or any(type(x) is not int or not 33<=x<=126 for x in labels)):
        raise ValueError("Eight explicit ASCII33..126 targets")
    if type(position) is not int or not 0<=position<63:
        raise ValueError("A fixed source-admitted missing byte position0..62")
    result=[]
    for row in feature_words:
        values=[]
        for word in row:
            if type(word) is not str or not 0<len(word)<=32:
                raise ValueError("Bounded canonical F64 hex string")
            x=float.fromhex(word)
            if not math.isfinite(x) or x.hex()!=word or abs(x)>2:
                raise ValueError("Canonical finite feature word within the explicit proposal box")
            values.append(Q.from_float(x))
        result.append(tuple(values)+(Q(1),))
    return tuple(result)

def _matrix(rows):
    return tuple(tuple(row) for row in rows)

def _affine(phi,matrix,work):
    columns=tuple(tuple(matrix[k][c] for k in range(17)) for c in range(CLASSES))
    return tuple(tuple(work.dot(row,col) for col in columns) for row in phi)

def exact_plan(feature_words,labels,position,*,retain):
    if not callable(retain):raise TypeError("A complete stage retainer is required")
    retain("interpolation_input",{"feature_words":feature_words,"labels":labels,"position":position})
    phi=inputs(feature_words,labels,position)
    work=Work(retain)
    gram=tuple(tuple(work.dot(a,b) for b in phi) for a in phi)
    retain("gram_return",{"matrix":gram,"counts":work.counts()})
    aug=[list(gram[i])+[Q(i==j) for j in range(ROWS)] for i in range(ROWS)]
    for k in range(ROWS):
        pivot=next((i for i in range(k,ROWS) if aug[i][k]!=0),None)
        if pivot is None:
            result={"status":"NOT_FULL_ROW_RANK_FOR_THIS_CONSTRUCTION",
                    "feature_words":feature_words,"labels":labels,"position":position,
                    "gram":gram,"elimination_prefix":_matrix(aug),"first_missing_pivot":k,
                    "counts":work.counts(),"shared_label_infeasibility_proven":False,
                    "model_or_codec_executed":False,"owner_constructed":False}
            retain("singular_construction_return",result)
            return result
        aug[k],aug[pivot]=aug[pivot],aug[k]
        denominator=aug[k][k]
        aug[k]=[work.op("div",x,denominator) for x in aug[k]]
        for i in range(ROWS):
            if i==k or aug[i][k]==0: continue
            factor=aug[i][k]
            aug[i]=[work.op("sub",a,work.op("mul",factor,b)) for a,b in zip(aug[i],aug[k])]
        retain("elimination_stage_return",{"pivot":k,"row_swapped_from":pivot,
                "matrix":_matrix(aug),"counts":work.counts()})
    inverse=tuple(tuple(row[ROWS:]) for row in aug)
    product=tuple(tuple(work.dot(gram[i],tuple(inverse[k][j] for k in range(ROWS)))
                        for j in range(ROWS)) for i in range(ROWS))
    retain("inverse_check_return",{"inverse":inverse,"product":product,"counts":work.counts()})
    if product!=tuple(tuple(Q(i==j) for j in range(ROWS)) for i in range(ROWS)):
        raise ArithmeticError("Exact Gram inverse check failed")
    right=tuple(tuple(work.dot(tuple(phi[i][k] for i in range(ROWS)),
                               tuple(inverse[i][j] for i in range(ROWS)))
                       for j in range(ROWS)) for k in range(17))
    retain("right_inverse_return",{"matrix":right,"counts":work.counts()})
    matrix=[[Q() for _ in range(CLASSES)] for _ in range(17)]
    for k in range(17):
        for i,label in enumerate(labels):
            c=label-33
            matrix[k][c]=work.op("add",matrix[k][c],right[k][i])
    peak=max(abs(x) for row in matrix for x in row)
    if peak==0: raise ArithmeticError("Nonzero labels cannot have zero right-inverse solution")
    alpha=min(Q(1),work.op("div",Q(4),peak))
    scaled=tuple(tuple(work.op("mul",alpha,x) for x in row) for row in matrix)
    retain("scaled_parameter_return",{"unscaled":_matrix(matrix),"peak":peak,
            "alpha":alpha,"matrix":scaled,"counts":work.counts()})
    logits=_affine(phi,scaled,work)
    retain("exact_logit_return_before_assert",{"logits":logits,"counts":work.counts()})
    expected=tuple(tuple(alpha if c==labels[i]-33 else Q() for c in range(CLASSES))
                   for i in range(ROWS))
    if logits!=expected or not 0<alpha<=1 or any(abs(x)>4 for row in scaled for x in row):
        raise ArithmeticError("Exact interpolation/margin/box check failed")
    result={"status":"EXACT_REAL_PROPOSAL","feature_words":feature_words,
            "labels":labels,"position":position,"matrix17x94":scaled,"alpha":alpha,
            "exact_logits":logits,"counts":work.counts(),"parameter_words":1598,
            "parameter_box":(-4,4),"full_row_rank":True,
            "model_or_codec_executed":False,"owner_constructed":False,
            "source_authentication_performed":False,
            "scope":"Exact affine arithmetic over declared retained F64 feature words"}
    retain("exact_proposal_return",result)
    return result

def rounded_plan(plan,*,retain):
    """Validate the exact witness, then propose F64 words and check their real logits.

    A positive returned real margin still requires actual head/codec checks.
    No owner is mutated and no actual argmax or NumPy operation is invoked.
    """
    if not callable(retain):raise TypeError("A complete stage retainer is required")
    retain("rounding_input",plan)
    if type(plan) is not dict or plan.get("status")!="EXACT_REAL_PROPOSAL":
        raise ValueError("An exact proposal with original feature/label inputs")
    phi=inputs(plan["feature_words"],plan["labels"],plan["position"])
    matrix=plan["matrix17x94"];alpha=plan["alpha"]
    if (type(alpha) is not Q or not 0<alpha<=1
        or max(abs(alpha.numerator).bit_length(),alpha.denominator.bit_length())>MAX_BITS
        or type(matrix) is not tuple or len(matrix)!=17
        or any(type(row) is not tuple or len(row)!=CLASSES for row in matrix)
        or any(type(x) is not Q or abs(x)>4 or
               max(abs(x.numerator).bit_length(),x.denominator.bit_length())>MAX_BITS
               for row in matrix for x in row)):
        raise ValueError("Complete bounded exact interpolation witness")
    work=Work(retain)
    expected=tuple(tuple(alpha if c==plan["labels"][i]-33 else Q() for c in range(CLASSES))
                   for i in range(ROWS))
    original=_affine(phi,matrix,work)
    retain("consumer_exact_witness_return",{"logits":original,"counts":work.counts()})
    if original!=expected:
        raise ValueError("Original feature/label/witness mismatch")
    words=[];converted=[];conversion_returns=0
    for row in matrix:
        wrow=[];qrow=[]
        for value in row:
            number=float(value)
            conversion_returns+=1
            if not math.isfinite(number) or abs(number)>4:
                raise ArithmeticError("Finite original head parameter box after conversion")
            wrow.append(number.hex());qrow.append(Q.from_float(number))
        words.append(tuple(wrow));converted.append(tuple(qrow))
    words=tuple(words);converted=tuple(converted)
    retain("converted_words_return",{"matrix17x94_words":words,
        "conversion_returns":conversion_returns,"parameter_box":(-4,4)})
    logits=_affine(phi,converted,work)
    margins=tuple(min(work.op("sub",logits[i][plan["labels"][i]-33],logits[i][c])
                         for c in range(CLASSES) if c!=plan["labels"][i]-33)
                  for i in range(ROWS))
    retain("converted_exact_logit_return",{"logits":logits,"margins":margins,
                                         "counts":work.counts()})
    rows=tuple({"ascii":c+33,"flattened_output_row":257*plan["position"]+c+33,
                "weight16_words":tuple(words[k][c] for k in range(FEATURES)),
                "bias_word":words[FEATURES][c]} for c in range(CLASSES))
    positive=all(value>0 for value in margins)
    result={"status":"F64_WORD_PROPOSAL" if positive else "ROUNDING_MARGIN_NOT_PRESERVED",
        "source_feature_words":plan["feature_words"],"labels":plan["labels"],
        "position":plan["position"],"edited_rows":rows,"parameter_words":1598,
        "exact_margin_of_converted_words":margins,"desired_real_winners":positive,
        "conversion_returns":conversion_returns,"named_arithmetic":work.counts(),
        "all_other_words_unchanged_required":True,"owner_constructed":False,
        "actual_head_or_codec_called":False,"source_authentication_performed":False,
        "machine_roundoff_enclosure_provided":False,"candidate_adopted":False}
    retain("rounded_proposal_return",result)
    return result
