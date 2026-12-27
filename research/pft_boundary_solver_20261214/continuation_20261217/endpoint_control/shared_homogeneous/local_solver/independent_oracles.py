"""Independent analytic/SciPy qualification; no model data or native execution."""
import hashlib, io, itertools, json, math, platform, sys, time, unittest
from pathlib import Path
from fractions import Fraction as F
import numpy as np
import scipy
from scipy.linalg import expm
from scipy.integrate import solve_ivp
import shared_control_contraction as control
from shared_moment_reachability import moments_from_rows, empty_moments
ROOT=Path(__file__).resolve().parent
METRICS={}
def pins():
    result={}
    for name in ('shared_control_contraction.py','shared_moment_reachability.py','independent_oracles.py'):
        raw=(ROOT/name).read_bytes()
        result[name]={'git_blob':hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest(),'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
    return result
def fro(x):return float(np.linalg.norm(x,ord='fro'))
def farray(rows):return np.asarray([[float(x) for x in row] for row in rows],dtype=float)
def scalar_moment(delta):
    return moments_from_rows([[1]],[[1+delta]],coordinate_contract='scalar-exact')
class IndependentOracles(unittest.TestCase):
    def test_scalar_boundary_and_outside_is_not_unreachable(self):
        limit=F(7,320)
        exact=control.diagnose_local_moments(scalar_moment(limit))
        self.assertEqual(exact.status,'admitted')
        self.assertEqual(exact.displacement_squared,F(49,102400))
        data=[]
        for sign in (-1,1):
            delta=limit*(1+sign*F(1,2**20))
            gate=control.diagnose_local_moments(scalar_moment(delta))
            data.append({'delta_exact':str(delta),'status':gate.status})
            if sign<0:
                result=control.solve_local_frames([[1.]],[[float(delta)]])
                self.assertAlmostEqual(float(result.gamma[0,0]),math.log1p(float(delta)),places=13)
            else:
                self.assertEqual(gate.status,'outside_proved_region')
                with self.assertRaises(control.OutsideProvedRegion):
                    control.solve_local_frames([[1.]],[[float(delta)]])
        boundary=control.solve_local_moments(scalar_moment(limit))
        self.assertLess(abs(float(boundary.gamma[0,0])-math.log1p(float(limit))),2e-13)
        stored_v=F.from_float(float(1+limit))
        METRICS['boundary']={'exact_status':exact.status,'converted_V_minus_one_squared':str((stored_v-1)**2),'converted_V_outside_conservative_gate':(stored_v-1)**2>limit**2,'nearby':data,'boundary_iterations':boundary.iterations}
    def test_partial_spd_oracle_and_time_scaling(self):
        u=np.eye(5)[:,:2];diag=np.asarray([1.01,.995])
        d=u@(np.diag(diag)-np.eye(2));expected=u@np.diag(np.log(diag))
        maximum=0.;energies=[]
        for duration in (.7,3.):
            result=control.solve_local_frames(u,d,duration=duration)
            self.assertLessEqual(result.compressed_dimension,4)
            self.assertLess(fro(result.gamma-expected),2e-13)
            for s in (0.,.17,.53,1.):
                f=np.diag([diag[0]**s,diag[1]**s,1.,1.,1.])
                a=np.diag([math.log(diag[0])/duration,math.log(diag[1])/duration,0.,0.,0.])
                maximum=max(maximum,fro(result.flow(s)-f),fro(result.control(s)-a))
                self.assertLess(maximum,3e-13)
            ideal=float(np.sum(np.log(diag)**2))/(2*duration)
            self.assertLess(abs(result.energy-ideal),1e-14)
            energies.append(result.energy*duration)
        self.assertLess(abs(energies[0]-energies[1]),1e-15)
        METRICS['partial_spd']={'maximum_flow_or_control_error':maximum,'time_scaled_energies':energies}
    def test_rank_one_turn_oracle_and_complement(self):
        u=np.eye(5)[:,:1];d=np.asarray([[0.],[.01],[.005],[0.],[0.]])
        a=.5*math.log1p(1/8000);theta=math.atan(1/math.sqrt(8000))
        w=np.asarray([[0.],[2/math.sqrt(5)],[1/math.sqrt(5)],[0.],[0.]])
        expected=a*u+theta*w
        result=control.solve_local_frames(u,d,duration=2.5)
        self.assertLess(fro(result.gamma-expected),2e-13)
        plane=np.concatenate((u,w),axis=1)
        complement=np.column_stack(([0.,1/math.sqrt(5),-2/math.sqrt(5),0.,0.],np.eye(5)[:,3:]))
        maximum=0.;complement_error=0.
        for s in (0.,.13,.51,1.):
            co,si=math.cos(theta*s),math.sin(theta*s)
            rotation=np.asarray([[co,-si],[si,co]])
            z=a*s;exprel=math.expm1(z)/z if z else 1.
            planar=rotation@np.asarray([[math.exp(z),theta*s*exprel],[0.,1.]])
            expected_flow=np.eye(5)+plane@(planar-np.eye(2))@plane.T
            ut=co*u+si*w;wt=-si*u+co*w
            expected_a=(a*ut+theta*wt)@ut.T/2.5
            maximum=max(maximum,fro(result.flow(s)-expected_flow),fro(result.control(s)-expected_a))
            complement_error=max(complement_error,fro((result.flow(s)-np.eye(5))@complement),fro(result.control(s)@complement),fro(complement.T@result.control(s)))
        self.assertLess(maximum,4e-13);self.assertLess(complement_error,3e-14)
        self.assertLess(abs(result.energy-(a*a+theta*theta)/5),1e-14)
        METRICS['rank_one']={'maximum_closed_form_error':maximum,'maximum_complement_error':complement_error,'iterations':result.iterations,'energy':result.energy}
    def test_noncommuting_known_shooting_and_independent_ode(self):
        d,r=6,2;q=np.eye(d)
        for i,j,angle in ((0,4,.37),(1,5,-.51),(2,4,.23)):
            rot=np.eye(d);c,s=math.cos(angle),math.sin(angle)
            rot[i,i]=rot[j,j]=c;rot[i,j]=-s;rot[j,i]=s;q=rot@q
        u=q[:,:r]
        gamma0=q@np.asarray([[.003,.004],[0.,-.002],[.006,0.],[0.,.005],[0.,0.],[0.,0.]])
        n0=gamma0@u.T
        self.assertGreater(fro(n0@n0.T-n0.T@n0),1e-5)
        target=expm(n0-n0.T)@expm(n0.T)
        displacement=(target-np.eye(d))@u;duration=.7
        result=control.solve_local_frames(u,displacement,duration=duration)
        gamma_error=fro(result.gamma-gamma0);self.assertLess(gamma_error,5e-13)
        y0=np.concatenate(((n0/duration).ravel(),np.eye(d).ravel(),[0.]))
        def rhs(t,y):
            a=y[:d*d].reshape(d,d);f=y[d*d:2*d*d].reshape(d,d)
            return np.concatenate(((a@a.T-a.T@a).ravel(),(a@f).ravel(),[.5*np.sum(a*a)]))
        ode=solve_ivp(rhs,(0.,duration),y0,method='DOP853',rtol=2e-11,atol=1e-13,dense_output=True)
        self.assertTrue(ode.success)
        max_flow=max_a=max_momentum=max_horizontal=0.
        for s in (0.,.17,.53,1.):
            sol=ode.sol(duration*s)
            aa=sol[:d*d].reshape(d,d);ff=sol[d*d:2*d*d].reshape(d,d)
            max_flow=max(max_flow,fro(result.flow(s)-ff));max_a=max(max_a,fro(result.control(s)-aa))
            max_momentum=max(max_momentum,fro(ff.T@aa-(n0/duration)@ff.T))
            w=ff@u;proj=w@np.linalg.pinv(w)
            max_horizontal=max(max_horizontal,fro(aa@(np.eye(d)-proj)))
        energy_error=abs(float(ode.y[-1,-1])-result.energy)
        self.assertLess(max_flow,2e-12);self.assertLess(max_a,2e-12)
        self.assertLess(max_momentum,1e-12);self.assertLess(max_horizontal,1e-12)
        self.assertLess(energy_error,2e-14)
        frame_rotation=np.asarray([[.6,-.8],[.8,.6]])
        rebased=control.solve_local_frames(u@frame_rotation,displacement@frame_rotation,duration=duration)
        equivariance=fro(rebased.n-result.n);self.assertLess(equivariance,1e-12)
        METRICS['noncommuting_ode']={'gamma_error':gamma_error,'max_flow_error':max_flow,'max_control_error':max_a,'max_momentum_residual':max_momentum,'max_horizontal_residual':max_horizontal,'energy_error':energy_error,'coordinate_equivariance_error':equivariance,'ode_nfev':ode.nfev,'compressed_dimension':result.compressed_dimension,'expected_maximum_dimension':2*r}
    def test_exact_moment_bridge_shards_and_hidden_incompatibility(self):
        x=[[1,0,0,0,0],[2,0,0,0,0],[-1,0,0,0,0]]
        v=[F(1),F(1,100),F(1,200),F(0),F(0)]
        y=[[F(row[0])*z for z in v] for row in x]
        whole=moments_from_rows(x,y,coordinate_contract='moment-oracle')
        gate=control.diagnose_local_moments(whole)
        self.assertEqual(gate.status,'admitted');self.assertEqual(gate.displacement_squared,F(1,8000))
        self.assertEqual(whole.target_energy,F(24003,4000))
        shards=[moments_from_rows([a],[b],coordinate_contract='moment-oracle') for a,b in zip(x,y)]
        maximum=0.
        for ordering in itertools.permutations(range(3)):
            merged=empty_moments(5,coordinate_contract='moment-oracle')
            for index in ordering:merged=merged.merge(shards[index])
            self.assertEqual(merged,whole)
            result=control.solve_local_moments(merged)
            maximum=max(maximum,fro(result.apply(farray(x).T)-farray(y).T))
        self.assertLess(maximum,1e-12)
        bad=[row.copy() for row in y]
        for i,t in enumerate((2,-1,0)):bad[i][4]+=F(t,100)
        inconsistent=moments_from_rows(x,bad,coordinate_contract='moment-oracle')
        self.assertEqual(inconsistent.gram,whole.gram);self.assertEqual(inconsistent.cross,whole.cross)
        self.assertEqual(inconsistent.target_energy-whole.target_energy,F(1,2000))
        rejected=control.diagnose_local_moments(inconsistent);self.assertEqual(rejected.status,'not_reachable')
        with self.assertRaises(control.EndpointNotReachable):control.solve_local_moments(inconsistent)
        METRICS['moments']={'exact_distance_squared':str(gate.displacement_squared),'merge_orders':6,'maximum_original_row_endpoint_error':maximum,'same_S_B_extra_e':str(inconsistent.target_energy-whole.target_energy),'incompatible_status':rejected.status}
    def test_zero_rank_is_identity(self):
        result=control.solve_local_moments(empty_moments(4,coordinate_contract='empty'))
        self.assertEqual(result.rank,0);self.assertEqual(result.energy,0.)
        np.testing.assert_array_equal(result.flow(.37),np.eye(4))
        np.testing.assert_array_equal(result.control(.37),np.zeros((4,4)))
        METRICS['rank_zero']={'rank':result.rank,'energy':result.energy}
    def test_floating_range_failure_is_not_unreachability(self):
        with self.assertRaises(control.NumericalRangeError):
            control.solve_local_frames([[1.]],[[1e-200]],duration=1.)
        tiny=control.solve_local_frames([[1.]],[[1e-200]],duration=1e-300)
        self.assertGreater(tiny.energy,0.);self.assertLess(abs(tiny.energy/5e-101-1),2e-14)
        self.assertEqual(tiny.flow(1.)[0,0],1.);self.assertGreater(tiny.flow_increment(1.)[0,0],0.)
        epsilon=F(1,10**8)
        x=[[1,1,1],[1,1+epsilon,1-epsilon]]
        y=[[F(1001,1000)*z for z in row] for row in x]
        stats=moments_from_rows(x,y,coordinate_contract='ill-conditioned')
        gate=control.diagnose_local_moments(stats);self.assertEqual(gate.status,'admitted')
        with self.assertRaises(control.NumericalRangeError):control.solve_local_moments(stats)
        METRICS['range']={'small_energy':tiny.energy,'small_control':float(tiny.control(0.)[0,0]),'full_flow_rounds_to_identity':True,'positive_increment_preserved':float(tiny.flow_increment(1.)[0,0]),'exact_ill_conditioned_gate':gate.status,'classification':'NumericalRangeError, not EndpointNotReachable'}
    def test_global_reachability_and_local_scope_stay_distinct(self):
        x=[[1,0],[0,1]]
        orientation=moments_from_rows(x,[[-1,0],[0,1]],coordinate_contract='global')
        with self.assertRaises(control.EndpointNotReachable):control.solve_local_moments(orientation)
        collapse=moments_from_rows(x,[[1,0],[0,0]],coordinate_contract='global')
        with self.assertRaises(control.EndpointNotReachable):control.solve_local_moments(collapse)
        positive=moments_from_rows(x,[[F(103,100),0],[0,F(103,100)]],coordinate_contract='global')
        self.assertEqual(control.diagnose_local_moments(positive).status,'outside_proved_region')
        with self.assertRaises(control.OutsideProvedRegion):control.solve_local_moments(positive)
        METRICS['classification']={'orientation_reversal':'EndpointNotReachable','rank_collapse':'EndpointNotReachable','positive_scaling_1_03':'OutsideProvedRegion'}

if __name__=='__main__':
    destination=ROOT/(sys.argv[1] if len(sys.argv)>1 else 'INDEPENDENT_RECEIPT.attempt1.json')
    if destination.exists():raise SystemExit('refusing to overwrite receipt')
    before=pins();started=time.perf_counter();stream=io.StringIO()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(IndependentOracles)
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite)
    elapsed=time.perf_counter()-started;after=pins()
    receipt={'kind':'independent_analytic_and_scipy_oracle_qualification','source_pins_before':before,'source_pins_after':after,'source_bytes_unchanged':before==after,'python':sys.version,'platform':platform.platform(),'numpy':np.__version__,'scipy':scipy.__version__,'tests_run':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'skipped':len(result.skipped),'wall_seconds':elapsed,'metrics':METRICS,'test_output':stream.getvalue(),'binary64_not_interval_certificate':True,'model_data_used':False,'hia_native_execution':False,'legacy_moment_pin_note':'Isolated copy removes exactly one redundant trailing LF from root working copy to execute original a4459b4 bytes. Root files were not modified; SOURCE_FREEZE.json records both SHA identities.'}
    destination.write_text(json.dumps(receipt,indent=2,allow_nan=False)+'\n')
    print(stream.getvalue(),end='')
    print(json.dumps({'receipt':str(destination),'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),'wall_seconds':elapsed,'source_unchanged':before==after}))
    raise SystemExit(0 if result.wasSuccessful() and before==after else 1)
