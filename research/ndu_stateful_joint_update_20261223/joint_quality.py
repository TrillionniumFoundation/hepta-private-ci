"""Source-only calibrated training proxy; actual codec quality is separate."""
from dataclasses import dataclass
import hashlib,math
import torch
import neural_media_codecs as codec
from stateful_phase_media import checked
CONTEXTS=tuple(range(8,16))
@dataclass(frozen=True)
class ProxyRecord:
    mode:int
    context_position:int
    loss:torch.Tensor
    q:torch.Tensor
    corrected:torch.Tensor

class TargetPanel:
    """Fixed train-only targets, never passed to tree generation."""
    def __init__(self,payloads):
        if (type(payloads)is not tuple or len(payloads)!=8
                or any(type(row)is not tuple or len(row)!=4 for row in payloads)):
            raise ValueError("Eight ordered training contexts and four target bytes")
        decoded=[];self.target_identities=[]
        for i,row in enumerate(payloads):
            values=[]
            for m,raw in enumerate(row):
                if type(raw)is not bytes:raise ValueError("Original target bytes required")
                result=codec.decode(m,raw)
                if result[0] is not True:raise ValueError("Valid training target required")
                values.append(result[1])
                self.target_identities.append({"context":CONTEXTS[i],"mode":m,
                    "bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()})
            decoded.append(values)
        self.tokens=tuple(torch.tensor(list(row[0])+[256],dtype=torch.int64,device="cpu")
                          for row in decoded)
        if any(not 1<=len(t)<=64 for t in self.tokens):raise ValueError("Bytes plus EOS must fit")
        self.normalized={}
        for m in (1,2,3):
            value=torch.tensor([row[m] for row in decoded],dtype=torch.float64,device="cpu")
            value=value/32768 if m==2 else value/127.5-1
            checked(value,(8,codec.LENGTHS[m]),torch.float64,"normalized targets")
            if bool((value.abs()>1).any()):raise ValueError("Normalized target range")
            self.normalized[m]=value
        self.zero_loss={m:value.square().mean(dim=1) for m,value in self.normalized.items()}
        self.scales={0:torch.tensor(math.log(257),dtype=torch.float64,device="cpu")}
        self.zero_loss[0]=torch.ones((8,),dtype=torch.float64)*self.scales[0]
        for m in (1,2,3):
            scale=self.zero_loss[m].mean()
            checked(scale,(),torch.float64,"fixed raw-zero calibration")
            if not bool(scale>0):raise ValueError("Zero calibration rejected; no epsilon")
            self.scales[m]=scale
        self.scales_f64=torch.stack([self.scales[m] for m in range(4)])
        self.normalized_zero_loss={m:self.zero_loss[m]/self.scales[m] for m in range(4)}
        self.zero_q={m:torch.exp(-self.normalized_zero_loss[m]) for m in range(4)}

    def score(self,context_position,mode,raw):
        if type(context_position)is not int or context_position not in range(8):
            raise ValueError("Fixed training context position")
        if type(mode)is not int or mode not in range(4):raise ValueError("Modality")
        shape=(64,257) if mode==0 else (codec.LENGTHS[mode],)
        checked(raw,shape,torch.float32,"actual original head")
        x=raw.to(torch.float64)
        if mode==0:
            log_partition=torch.logsumexp(x,dim=1)
            losses=[]
            for tokens in self.tokens:
                rows=torch.arange(len(tokens),dtype=torch.int64,device="cpu")
                losses.append((log_partition[:len(tokens)]-x[rows,tokens]).mean())
            loss=torch.stack(losses)
        else:
            loss=(x.unsqueeze(0)-self.normalized[mode]).square().mean(dim=1)
        checked(loss,(8,),torch.float64,"all-target loss")
        if bool((loss<0).any()):raise ValueError("Negative represented loss")
        scaled=loss/self.scales[mode]
        checked(scaled,(8,),torch.float64,"scaled loss")
        q=torch.exp(-scaled)
        checked(q,(8,),torch.float64,"calibrated matching scores")
        if bool(((q<0)|(q>1)).any()):raise ValueError("Calibrated q range")
        correct=q[context_position]
        wrong=torch.stack([q[j] for j in range(8) if j!=context_position]).mean()
        score=.25+.75*correct-.25*wrong
        checked(score,(),torch.float64,"absolute-plus-pairing score")
        if bool(score<0) or bool(score>1):raise ValueError("Corrected score range")
        return ProxyRecord(mode,context_position,loss,q,score)

    def metadata(self):
        return {"schema":"stateful-joint-calibrated-targets-v1",
          "context_order":list(CONTEXTS),"target_identities":self.target_identities,
          "text_tokens":[t.tolist() for t in self.tokens],
          "text_effective_lengths":[len(t) for t in self.tokens],
          "text_prefix_rule":"At most 63 valid UTF8 target bytes plus one EOS; no EOS padding loss.",
          "normalization":"Image/video v/127.5-1; audio v/32768; raw head words lifted to F64.",
          "audio_actual_codec_difference":"Actual emission rounds 32767*raw; decoded feedback uses /32768; unchanged.",
          "calibration":"text log(257); others mean of eight raw-zero normalized MSEs",
          "zero_scale":"reject_without_epsilon",
          "zero_baseline_q_means":{str(m):float(self.zero_q[m].mean()) for m in range(4)},
          "zero_baseline_note":"Mean normalized loss is one; mean exp(-loss/b) is generally above exp(-1), not equal.",
          "corrected_score":"1/4+3*q_correct/4-mean(q_wrong)/4",
          "actual_codec_quality":False,
          "positive_CE_excludes_input_independence_claimed":False,
          "G_tie_rule":"torch.amin equal tie subgradient; objective is not globally smooth"}

def terminal_utility(q4,depth):
    checked(q4,(4,),torch.float64,"four corrected modal qualities")
    if type(depth)is not int or depth not in (0,1,2):raise ValueError("Terminal depth")
    return q4.sum()/8+torch.amin(q4)/2
