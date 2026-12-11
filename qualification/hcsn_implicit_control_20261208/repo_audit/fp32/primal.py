"""Finite-precision primal diagnostic for the sealed 4+4 dual classifier.

The FP32 path executes rates, banded solves, renewal prices, state propagation,
boundary controls, feature reduction, normalization and readout in FP32.
It never calls the FP64 producer or merely casts a producer's output. FP64 is
available only to qualify this port against the sealed reference arithmetic.

This is a diagnostic implementation, not a replacement production acceptance
contract. It records FP64/FP32 mass checks separately and refuses nonfinite
arithmetic, nonpositive rates or a nonpositive renewal denominator.
"""
from pathlib import Path
import hashlib
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = (ROOT if (ROOT/"classifier.py").is_file() else
             ROOT / "hepta-hcsn-research/qualification/hcsn_implicit_control_20261208")
GEOMETRY = REFERENCE / "upstream/varpro_pilot/source/geometry.npz"
GEOMETRY_SHA256 = "ef269b1af65d381b9471a59d25712c07478d3bc70ab553ef46c34c8fbe0af1a7"
LOWER, CELLS, GRID, CLASSES = 4, 8, 26, 10
EDGES = tuple((i,i) for i in range(CELLS)) + tuple((i,j) for i in range(LOWER,CELLS) for j in range(LOWER))
SHAPES = {"input":(LOWER,5), "bias":(CELLS,), "direct":(CELLS,2),
          "boundary":(CELLS,2), "level":(len(EDGES),), "boundary_bias":(CELLS,),
          "decay_raw":(CELLS,), "initial_boundary":(CELLS,), "initial_control":(CELLS,),
          "readout":(2*LOWER,CLASSES), "offset":(CLASSES,),
          "center":(2*LOWER,), "scale":(2*LOWER,)}


class FinitePrecisionPrimal:
    def __init__(self, pricing="live", arm="moving_boundary", dt=.025, discount=.3,
                 dtype=np.float32, geometry_path=GEOMETRY):
        self.dtype = np.dtype(dtype)
        if self.dtype not in (np.dtype(np.float32), np.dtype(np.float64)):
            raise ValueError("This diagnostic supports only FP32 or qualification FP64")
        if pricing not in ("live","frozen") or arm not in ("moving_boundary","current_control"):
            raise ValueError("Unknown pricing or boundary arm")
        if dt not in (.025,.0125,.00625) or not np.isfinite(discount) or discount <= 0:
            raise ValueError("Invalid finite-clock contract")
        geometry_path = Path(geometry_path)
        if hashlib.sha256(geometry_path.read_bytes()).hexdigest() != GEOMETRY_SHA256:
            raise ValueError("Pinned geometry changed")
        self.f = self.dtype.type
        with np.load(geometry_path,allow_pickle=False) as data:
            self.geo = {k:np.asarray(data[k],dtype=self.dtype).copy() for k in data.files}
        self.pricing, self.arm = pricing, arm
        self.dt, self.discount = self.f(dt), self.f(discount)
        self.beta, self.diffusion = self.f(.004/1.3), self.f(.004)
        self.age = round(.05/dt)
        self.z = self.f(np.exp(-self.discount*self.dt))
        self.lam = self.f(-np.expm1(-self.discount*self.dt)/self.dt)
        self.wait = self.f(np.power(self.z,self.f(self.age)))
        self.factors = np.power(self.z,np.arange(1,self.age+1,dtype=self.dtype))
        self._frozen = None
        self.audit = {}
        self.minimum_renewal_denominator = np.inf
        for name,value in self.geo.items():
            self.check("geometry_"+name,value)
        self.check("discount_constants",np.array([self.z,self.lam,self.wait],dtype=self.dtype))
        self.check("age_factors",self.factors)

    def check(self,name,value):
        value = np.asarray(value)
        if value.dtype != self.dtype:
            raise ArithmeticError(f"Unexpected arithmetic promotion at {name}: {value.dtype}")
        if not np.isfinite(value).all():
            raise ArithmeticError("Nonfinite diagnostic intermediate: "+name)
        self.audit[name] = self.audit.get(name,0)+1
        return value

    def bernoulli(self,z):
        z = self.check("bernoulli_input",z)
        f = self.f
        value = np.empty_like(z)
        small = abs(z) < f(1e-3)
        x = z[small]
        value[small] = f(1)-x/f(2)+x*x/f(12)-x**4/f(720)+x**6/f(30240)
        right,left = z > f(60), z < f(-60)
        x = z[right]
        e = np.exp(-x)
        value[right] = x*e/(f(1)-e)
        x = z[left]
        e = np.exp(x)
        value[left] = -x/(f(1)-e)
        middle = ~(small|right|left)
        x = z[middle]
        value[middle] = x/np.expm1(x)
        return self.check("bernoulli_value",value)

    def rates(self,control):
        f = self.f
        u = self.check("rate_control",control)
        dx = self.geo["dx"]
        pe = (f(.48)-self.beta*u[...,None]-self.geo["force"])*dx/self.diffusion
        scale = self.diffusion/(dx*dx)
        up,down = scale*self.bernoulli(-pe),scale*self.bernoulli(pe)
        up[...,-1] = f(0)
        self.check("rate_up",up)
        self.check("rate_down",down)
        if np.any(up[...,:-1] <= 0) or np.any(down <= 0):
            raise ArithmeticError("Rate underflow or nonpositive rate")
        return up,down

    def solve(self,up,down,rhs,dt,transpose=False):
        f = self.f
        dt = f(dt)
        diagonal = f(1)+dt*(up+down)
        lower = -dt*(down[...,1:] if transpose else up[...,:-1])
        upper = -dt*(up[...,:-1] if transpose else down[...,1:])
        out = np.broadcast_to(rhs,up.shape).copy()
        self.check("solve_rhs",out)
        for k in range(1,GRID):
            factor = lower[...,k-1]/diagonal[...,k-1]
            diagonal[...,k] -= factor*upper[...,k-1]
            out[...,k] -= factor*out[...,k-1]
        self.check("solve_eliminated_diagonal",diagonal)
        if np.any(diagonal <= 0):
            raise ArithmeticError("Lost positive Thomas pivot")
        out[...,-1] /= diagonal[...,-1]
        for k in range(GRID-2,-1,-1):
            out[...,k] = (out[...,k]-upper[...,k]*out[...,k+1])/diagonal[...,k]
        return self.check("solve_result",out)

    def value_fields(self,control):
        control = self.check("pricing_control",np.asarray(control,dtype=self.dtype))
        original_shape = control.shape
        if self.pricing == "frozen":
            if self._frozen is not None:
                return self.check("cached_value_fields",np.broadcast_to(self._frozen,original_shape+self._frozen.shape))
            control = np.asarray(0.,dtype=self.dtype)
        up,down = self.rates(control)
        def resolve(rhs):
            return self.solve(up,down,rhs,self.f(1)/self.lam,transpose=True)/self.lam
        exit_rate = np.zeros_like(up)
        exit_rate[...,0] = down[...,0]
        hit = self.z*resolve(exit_rate)
        single = self.dt*self.geo["reward"][:,0]+self.z*resolve(self.geo["reward"][:,0])
        reset = self.geo["reset"]
        denominator = self.f(1)-self.wait*(hit@reset)
        self.check("renewal_denominator",denominator)
        self.minimum_renewal_denominator = min(self.minimum_renewal_denominator,float(np.min(denominator)))
        if np.any(denominator <= 0):
            raise ArithmeticError("Lost positive renewal denominator")
        tail = self.wait*(single@reset)
        event = hit/denominator[...,None]
        call = single+hit*(tail/denominator)[...,None]
        def complete(value):
            return np.concatenate([value,(value@reset)[...,None]*self.factors],axis=-1)
        fields = np.stack([complete(call),complete(event)],axis=-1)
        self.check("value_fields",fields)
        if np.any(fields < 0):
            raise ArithmeticError("Negative value field")
        if self.pricing == "frozen":
            self._frozen = fields.copy()
            fields = np.broadcast_to(fields,original_shape+fields.shape)
        return fields

    def forward(self,params,inputs):
        f = self.f
        if set(params) != set(SHAPES):
            raise ValueError("Unexpected parameter keys")
        p = {k:np.asarray(params[k],dtype=self.dtype) for k in SHAPES}
        for name,shape in SHAPES.items():
            if p[name].shape != shape:
                raise ValueError("Wrong shape: "+name)
            self.check("parameter_"+name,p[name])
        if np.any(p["scale"] <= 0):
            raise ArithmeticError("Nonpositive stored feature scale")
        x = self.check("input",np.asarray(inputs,dtype=self.dtype))
        if x.ndim != 3 or x.shape[-1] != 5 or min(x.shape[:2]) < 1:
            raise ValueError("Expected nonempty batch,time,5 inputs")
        n,steps = x.shape[:2]
        state = np.zeros((n,CELLS,GRID+self.age),dtype=self.dtype)
        state[...,:GRID] = self.geo["reset"]
        s = np.broadcast_to(p["initial_boundary"],(n,CELLS)).copy()
        previous_control = np.broadcast_to(p["initial_control"],(n,CELLS)).copy()
        matrix = np.zeros((CELLS,CELLS),dtype=self.dtype)
        for value,(receiver,sender) in zip(p["level"],EDGES,strict=True):
            matrix[receiver,sender] = value
        sigmoid = f(1)/(f(1)+np.exp(-p["decay_raw"]))
        gamma = f(.2)+f(3.8)*sigmoid
        fields = self.value_fields(previous_control)
        mass_error, minimum_state, total_events = 0.,0.,0.
        for k in range(steps):
            moment = self.check("law_value_moment",np.sum(state[...,None]*fields,axis=-2,dtype=self.dtype))
            drive = p["bias"]+np.sum(moment*p["direct"],axis=-1,dtype=self.dtype)
            drive[:,:LOWER] += x[:,k]@p["input"].T
            q = f(30)*np.tanh(drive/f(30))
            velocity = f(5)*np.tanh((-gamma*s+p["boundary_bias"]+np.sum(moment*p["boundary"],axis=-1,dtype=self.dtype))/f(5))
            control = q+s-s@matrix.T
            if self.arm == "moving_boundary":
                control += velocity
            self.check("control",control)
            up,down = self.rates(control)
            active = self.solve(up,down,state[...,:GRID],self.dt)
            event = self.dt*down[...,0]*active[...,0]
            state = np.concatenate([active+self.geo["reset"]*state[...,GRID,None],state[...,GRID+1:],event[...,None]],axis=-1)
            s += self.dt*velocity
            self.check("active_age_state",state)
            self.check("boundary_state",s)
            self.check("physical_boundary",np.exp(self.beta*s))
            fields = self.value_fields(control)
            mass_error = max(mass_error,float(np.max(abs(np.sum(state,axis=-1,dtype=self.dtype)-f(1)))))
            minimum_state = min(minimum_state,float(np.min(state)))
            total_events += float(np.sum(event,dtype=self.dtype))
        moments = self.check("final_law_value_moment",np.sum(state[...,None]*fields,axis=-2,dtype=self.dtype))
        feature = moments[:,LOWER:].reshape(n,2*LOWER)
        standardized = self.check("standardized_feature",(feature-p["center"])/p["scale"])
        prediction = self.check("prediction",standardized@p["readout"]+p["offset"])
        return dict(prediction=prediction,features=feature,standardized_features=standardized,
                    final_state=state,final_value_fields=fields,final_boundary_state=s,
                    mass_error=mass_error,minimum_state=minimum_state,
                    events_per_cell=total_events/(n*CELLS),
                    minimum_renewal_denominator=self.minimum_renewal_denominator,
                    fp64_mass_gate_would_pass=mass_error<=1e-9 and minimum_state>=-1e-13,
                    diagnostic_mass_gate=1e-4,
                    diagnostic_mass_gate_passed=mass_error<=1e-4 and minimum_state>=-1e-7,
                    dtype=self.dtype.name,dtype_audit_counts=self.audit.copy())
