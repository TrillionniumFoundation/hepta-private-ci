"""Hard-spike graph from the repaired four-arm T4 source."""
from study import D, nn, torch

class LIFBlock(nn.Module):
    """Hard 0/1 forward spikes with sigmoid surrogate gradient and detached threshold reset."""
    def __init__(self):
        super().__init__()
        self.pre=nn.LayerNorm(D)
        self.after=nn.LayerNorm(D)
        self.ff=nn.Sequential(nn.Linear(D,4*D),nn.GELU(),nn.Linear(4*D,D))
        self.send=nn.Linear(D,896)
        self.receive=nn.Linear(896,D)

    def spikes(self,x):
        drive=self.send(self.after(x+self.ff(self.pre(x)))).float()
        voltage=torch.zeros_like(drive[:,0]);items=[]
        for current in drive.unbind(1):
            voltage=.8*voltage+current
            hard=(voltage>=1.).to(voltage.dtype)
            soft=torch.sigmoid(4*(voltage-1.))
            event=hard+(soft-soft.detach())
            voltage=voltage-hard.detach()
            items.append(event)
        return torch.stack(items,dim=1)

    def forward(self,x):
        return self.receive(self.spikes(x))
