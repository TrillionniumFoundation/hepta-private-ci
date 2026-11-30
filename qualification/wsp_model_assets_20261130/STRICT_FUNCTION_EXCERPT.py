def strict_same_wall_option(bank):
 grid,equity,finite,info=bank
 B=info['B'];beta=fin.rm;strike=B*(1-1/beta);put=(strike-B)*np.exp(beta*grid)
 slope=beta*(strike-B)/B;ode=fin.D*beta**2+fin.mu*beta-fin.r
 independent_beta=(-fin.mu-math.sqrt(fin.mu**2+2*fin.r*fin.sigma**2))/fin.sigma**2
 canonical=(strike-B)*(B*np.exp(grid)/B)**independent_beta
 exercise_floor=np.maximum(strike-B*np.exp(grid),0.)
 assert beta<0 and len(grid)==len(equity)==len(put)==12 and abs(ode)<1e-12 and abs(slope+1)<1e-12
 assert np.all(put>=exercise_floor-1e-12) and np.all(np.diff(put)<0.) and np.max(np.abs(put-canonical))<1e-11
 assert hashlib.sha256(put.astype('<f8').tobytes()).hexdigest()=='bf91daf3871f340ce5d7252862363afb8efde4b4cd38728a8c60a9121252051d'
 quotes={'contract':'matched perpetual American put','equity_wall':B,'strike':strike,'negative_root':beta,'payout':fin.payout,'sigma':fin.sigma,'risk_free':fin.r,'ODE_residual':ode,'put_value_at_wall':strike-B,'slope_V_at_wall':slope,'equity_at_wall':info['equity_at_B'],'equity_slope_logV_at_wall':info['equity_slope_at_B'],'max_abs_continuation_error':float(np.max(np.abs(put-canonical))),'minimum_exercise_slack':float(np.min(put-exercise_floor)),'equity_quotes_sha256':hashlib.sha256(equity.astype('<f8').tobytes()).hexdigest(),'grid_sha256':hashlib.sha256(grid.astype('<f8').tobytes()).hexdigest(),'old_finite_channel_sha256':hashlib.sha256(finite.astype('<f8').tobytes()).hexdigest(),'new_put_sha256':hashlib.sha256(put.astype('<f8').tobytes()).hexdigest(),'new_put_quotes':put.tolist()}
 report['strict_contract']=quotes;Path('strict-option.json').write_text(json.dumps(quotes,indent=2)+'\n')
 return grid,equity,put,info
