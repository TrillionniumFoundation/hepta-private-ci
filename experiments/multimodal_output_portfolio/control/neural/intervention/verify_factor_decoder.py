import itertools,json,pathlib,numpy as np,hashlib
import argparse
parser=argparse.ArgumentParser(description="Rebuild the 64-template factor decoder on retained request-zero outputs.")
parser.add_argument("--results",required=True)
parser.add_argument("--output",required=True)
args=parser.parse_args()
folder=pathlib.Path(args.results).resolve()
destination=pathlib.Path(args.output).resolve()
if destination==folder or folder in destination.parents:
 raise ValueError("output must not overwrite the frozen input directory")
destination.parent.mkdir(parents=True,exist_ok=True)
r=json.loads((folder/"result.json").read_text())
assert hashlib.sha256((folder/"result.json").read_bytes()).hexdigest()=="7943a92e405e43d8d62f0c6489a36e09fda1b1c739cb7406ef544b4d8f894a8a"
assert hashlib.sha256((folder/"request_tables.npz").read_bytes()).hexdigest()==r["tables_sha256"]
with np.load(folder/"request_tables.npz",allow_pickle=False) as a:
 ids=np.concatenate([a[k+"_target_factor"] for k in ("iid","ood")]).astype(int)
 assert set(ids)==set(range(64))
 first=[np.flatnonzero(ids==i)[0] for i in range(64)]
 templates=[np.concatenate([a[f"{k}_target_{m}"] for k in ("iid","ood")])[first].astype(float) for m in range(4)]
 tokens=templates[0].reshape(64,4,8).argmax(-1)
 assert np.array_equal(tokens[:,:3],np.array(list(itertools.product(range(4),repeat=3))))
 count=changed=correct=agree=0; gap=0.
 for run in r["runs"]:
  for split,context in itertools.product(("iid","ood"),("initial_only","latest")):
   stem=f'{run["seed"]}_{run["mode"]}_{run["training_arm"]}_{split}_{context}'
   p=[a[stem+f"_example0_prediction_{m}"].astype(float) for m in range(4)]
   z=p[0].reshape(21,4,8); z=z-z.max(-1,keepdims=True)
   lp=z-np.log(np.exp(z).sum(-1,keepdims=True))
   scores=[-sum(lp[:,j,tokens[:,j]] for j in range(4))/4]+[np.mean((p[m][:,None]-templates[m][None])**2,axis=-1) for m in range(1,4)]
   pred=np.stack([q.argmin(1) for q in scores],axis=1)
   old=a[stem+"_factor"][:,0].astype(int)
   regret=max(float((q[np.arange(21),old[:,m]]-q.min(1)).max()) for m,q in enumerate(scores))
   gap=max(gap,regret); assert regret<=2e-6
   changed+=int((pred!=old).sum()); count+=old.size
   correct+=int((pred==a[split+"_target_factor"][0]).all(1).sum())
   agree+=int((pred==pred[:,:1]).all(1).sum())
out=dict(schema="intervention-retained-output-factor-audit-v1",complete=True,source_sha256=hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),factor_argmins=count,exact_argmin_disagreements=changed,maximum_choice_regret=gap,independent_all_four_correct=correct,independent_all_four_agree=agree,portfolios=count//4,result_sha256=hashlib.sha256((folder/"result.json").read_bytes()).hexdigest(),scope="All retained request-zero predictions; dictionary rebuilt from complete 64 target IDs in retained data. Does not rerun generator or claim all-request prediction replay. Fixed2e-6 score-regret tolerance.")
destination.write_text(json.dumps(out,indent=2)+"\n")
print(json.dumps(out,indent=2))
