"""Load only the original policy and its public features, preserving its AST."""
from pathlib import Path
from types import SimpleNamespace
import ast,hashlib
from event_io import read,need

def definitions(path,names,constants,namespace):
 raw=read(path);tree=ast.parse(raw,filename=str(path));nodes=[];found=set()
 for node in tree.body:
  if isinstance(node,(ast.FunctionDef,ast.ClassDef)) and node.name in names:
   nodes.append(node);found.add(node.name)
  elif isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name) and node.targets[0].id in constants:
   nodes.append(node);found.add(node.targets[0].id)
 need(found==set(names)|set(constants),'exact original definition whitelist')
 module=ast.Module(body=nodes,type_ignores=[])
 need(not any(isinstance(n,ast.Name) and n.id=='checked_mm' for n in ast.walk(module)),'no checked reduction substitution')
 exec(compile(module,str(path),'exec'),namespace)
 return namespace,dict(raw_sha256=hashlib.sha256(raw).hexdigest(),
  selected_AST_sha256=hashlib.sha256(ast.dump(module).encode()).hexdigest(),
  MatMult_nodes=sum(isinstance(n,ast.MatMult) for n in ast.walk(module)),
  definitions=sorted(found),AST_transforms=0),module

def load(root,np):
 root=Path(root);identity={}
 legacy,identity['legacy_task'],_=definitions(root/'legacy_task.py',{'public_features'},set(),{'np':np})
 public,identity['joint_task'],_=definitions(root/'joint_task.py',{'public_features'},set(),
  {'np':np,'legacy_public_features':legacy['public_features']})
 deploy,identity['joint_deploy'],tree=definitions(root/'joint_deploy.py',{'prior_mass','NumpyPolicy'},
  {'SCHEMA','THRESHOLDS'},{'np':np,'public_features':public['public_features']})
 cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='NumpyPolicy')
 predict=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
 need(sum(isinstance(n,ast.MatMult) for n in ast.walk(predict))==2,'two original head MatMult nodes')
 need(identity['legacy_task']['MatMult_nodes']==identity['joint_task']['MatMult_nodes']==0,'untransformed public arithmetic')
 identity['policy_class_AST_sha256']=hashlib.sha256(ast.dump(cls).encode()).hexdigest()
 identity['producer']='original NumPy AST, no MM transformation, no planning/truth loader'
 return SimpleNamespace(Actor=deploy['NumpyPolicy'],public=public['public_features'],identity=identity)
