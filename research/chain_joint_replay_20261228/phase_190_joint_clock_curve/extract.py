from pathlib import Path
import base64,json,zlib
d=Path(__file__).resolve().parent
info=json.loads(zlib.decompress(base64.b64decode((d/'inputs.zb64').read_bytes(),validate=True)))
good={k:v for k,v in info.items() if not k.endswith('JOINT_CLOCK_PUBLIC_EXECUTION_RECEIPT.json') and not k.endswith('.png') and not k.endswith('.svg') and not k.endswith('.log') and k.startswith('experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/') and k.split('/')[-1] in ('QUALIFICATION.json','ARTIFACTS_SHA256.json','analytic_service_portfolio.csv')}
assert len(good)==3
(d/'numeric.zb64').write_bytes(base64.b64encode(zlib.compress(json.dumps(good,sort_keys=True).encode(),9)))
