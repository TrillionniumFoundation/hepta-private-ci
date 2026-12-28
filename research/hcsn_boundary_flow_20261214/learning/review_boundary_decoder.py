"""Independent checks of decoder ordering and the startup-transient assumption."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from numpy.polynomial.chebyshev import chebval

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def rms(x):
    return float(np.sqrt(np.mean(np.asarray(x)**2)))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE/"decoder_independent_review.json")
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError("retain prior diagnostic")
    table_path=ROOT/"reference/liquidity_field_table_v1.json"
    table=json.loads(table_path.read_text())
    beta=np.asarray(table["chebyshev_coefficients"],dtype=np.float64)[:,0]
    eta,amplitude,scale=.7,.0004,.001
    low,high=-.24,.4
    n,period,k=2048,64.,3
    t=np.arange(n)*(period/n)
    frequency=2*np.pi*np.fft.fftfreq(n,d=period/n)
    mask=np.abs(np.fft.fftfreq(n)*n)<=k
    def message(z):
        argument=amplitude*np.tanh(z)/table["liquidity_half"]
        return chebval(argument,beta)/scale
    ends=message(np.array([low,high]))
    def inverse(y):
        target=np.clip(y,*ends)
        left=np.full(n,low);right=np.full(n,high)
        for _ in range(64):
            middle=(left+right)/2
            take=message(middle)<target
            left=np.where(take,middle,left)
            right=np.where(take,right,middle)
        return (left+right)/2
    def project(z):
        return np.fft.ifft(np.fft.fft(z)*mask).real
    def decode(y):
        modes=np.fft.fft(inverse(y))*mask
        return np.fft.ifft(.5*(1+1j*frequency/eta)*modes).real
    x=.05+.04*np.sin(2*np.pi*t/period)+.015*np.cos(6*np.pi*t/period)
    z=np.fft.ifft(2*eta/(eta+1j*frequency)*np.fft.fft(x)).real
    y=message(z)
    proper=rms(decode(y)-x)
    wrong_order=rms(decode(project(y))-x)
    startup_z=.1+.2*np.exp(-eta*t)
    startup_error=rms(decode(message(startup_z))-.05)
    startup_dc_bias=.5*float(np.mean(startup_z-.1))
    # This positive bias persists even though the true margin is DC-bandlimited
    # and the received message has no noise: the adaptation is not periodic.
    continuous_dc_bias=.1*(1-np.exp(-eta*period))/(eta*period)
    bounds_path=ROOT/"theory/boundary_channel_bounds_v1.json"
    bounds=json.loads(bounds_path.read_text())
    core=bounds["profiles"][1]
    minimum=core["normalized_boundary_derivative_lower"]["display_only"]
    maximum=core["normalized_boundary_derivative_upper"]["display_only"]
    omega=2*np.pi*k/period
    inverse_gain=np.sqrt(eta*eta+omega*omega)/(2*eta*minimum)
    transient_budget=float(inverse_gain*maximum*.2)
    # On a real discrete Fourier space, excluding the Nyquist index makes
    # the derivative skew-adjoint. Parseval uses sample RMS normalization.
    rng=np.random.default_rng(2026121407)
    vector=project(rng.normal(size=n))
    derivative=np.fft.ifft(1j*frequency*np.fft.fft(vector)).real
    parseval_gap=abs(rms(vector)**2-float(np.sum(np.abs(np.fft.fft(vector))**2)/(n*n)))
    skew_residual=abs(float(np.mean(vector*derivative)))
    checks={"noiseless_correct_order":proper<2e-12,
        "wrong_order_has_nonzero_bias":wrong_order>1e-9,
        "omitting_transient_is_false_even_at_zero_noise":startup_error>1e-4,
        "declared_transient_budget_covers_error":startup_error<=transient_budget,
        "finite_parseval":parseval_gap<1e-14,
        "real_band_derivative_skew":skew_residual<1e-14}
    if not all(checks.values()):
        raise ValueError("independent decoder assumptions check failed: "+str(checks))
    result={"schema":"hepta-independent-decoder-assumptions-v1","status":"pass","checks":checks,
        "contract":{"n":n,"period":period,"harmonic_cap":k,"eta":eta,"amplitude":amplitude,
                    "z_interval":[low,high],"noise":0},
        "source_sha256":{"script":digest(__file__),"table":digest(table_path),"rational_bounds":digest(bounds_path)},
        "noiseless_proper_order_margin_rms":proper,
        "noiseless_message_projection_before_inverse_margin_rms":wrong_order,
        "startup":{"c":.2,"margin":.05,"rms_error_if_ignored":startup_error,
            "sample_dc_bias":startup_dc_bias,"continuous_dc_bias":float(continuous_dc_bias),
            "conservative_declared_error_budget":transient_budget},
        "parseval_squared_norm_difference":parseval_gap,"derivative_skew_inner_product":skew_residual,
        "scope":"finite independent numerical check of ordering and explicit counterexamples to omitted assumptions; no learning, no continuous-noise sampling theorem"}
    args.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result,allow_nan=False))

if __name__=="__main__":
    main()

