"""Original AST heads; cached core only. No full Actor or context loading."""
import ast,copy,hashlib
from pathlib import Path
from types import SimpleNamespace
from event_io import need,read

def selected(path,names,constants,namespace):
 raw=read(path);tree=ast.parse(raw,filename=str(path));nodes=[];found=set()
 for n in tree.body:
  if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:
   nodes.append(n);found.add(n.name)
  elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in constants:
   nodes.append(n);found.add(n.targets[0].id)
 need(found==set(names)|set(constants),'exact selected definition whitelist')
 module=ast.Module(body=nodes,type_ignores=[])
 exec(compile(module,str(path),'exec'),namespace)
 return namespace,dict(raw_sha256=hashlib.sha256(raw).hexdigest(),
  selected_AST_sha256=hashlib.sha256(ast.dump(module).encode()).hexdigest(),definitions=sorted(found))

class CaptureHidden(ast.NodeTransformer):
 def visit_Call(self,node):
  self.generic_visit(node)
  if isinstance(node.func,ast.Attribute) and isinstance(node.func.value,ast.Name) and node.func.value.id=='np' and node.func.attr=='tanh':
   return ast.copy_location(ast.Call(func=ast.Name(id='capture_hidden',ctx=ast.Load()),args=[node],keywords=[]),node)
  return node

class RemoveCapture(ast.NodeTransformer):
 def visit_Call(self,node):
  self.generic_visit(node)
  if isinstance(node.func,ast.Name) and node.func.id=='capture_hidden':return node.args[0]
  return node

def load(root,np):
 root=Path(root);identities={}
 legacy,identities['legacy']=selected(root/'legacy_task.py',{'public_features'},set(),dict(np=np))
 public,identities['public']=selected(root/'joint_task.py',{'public_features'},set(),
  dict(np=np,legacy_public_features=legacy['public_features']))
 audit,identities['Gram_reference']=selected(root/'checked_replay.py',{'checked_mm'},{'AUDIT'},dict(np=np))
 raw=read(root/'joint_deploy.py');tree=ast.parse(raw,filename=str(root/'joint_deploy.py'))
 cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='NumpyPolicy')
 predict=next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='predict')
 statements=[n for n in predict.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='out' for t in n.targets)]
 need(len(statements)==1,'one original out assignment')
 original=ast.Module(body=[copy.deepcopy(statements[0])],type_ignores=[])
 need(sum(isinstance(n,ast.MatMult) for n in ast.walk(original))==2,'two original MatMults')
 captured=ast.fix_missing_locations(CaptureHidden().visit(copy.deepcopy(original)))
 need(ast.dump(RemoveCapture().visit(copy.deepcopy(captured)))==ast.dump(original),'captures preserve entire arithmetic AST')
 need(sum(isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='capture_hidden' for n in ast.walk(captured))==1,'capture exactly one hidden')
 outer=original.body[0].value
 need(isinstance(outer,ast.BinOp) and isinstance(outer.op,ast.Add) and isinstance(outer.left,ast.BinOp) and isinstance(outer.left.op,ast.MatMult),'original outer dot then bias')
 need(ast.unparse(outer.left.left)=="n['w2']" and ast.unparse(outer.right)=="n['b2']",'original outer matrix and bias')
 inner=outer.left.right
 need(isinstance(inner,ast.Call) and isinstance(inner.func,ast.Attribute) and inner.func.attr=='tanh','original hidden expression')
 partial=copy.deepcopy(original)
 partial.body[0].value.left.right=ast.copy_location(ast.Name(id='hidden',ctx=ast.Load()),inner)
 partial=ast.fix_missing_locations(partial)
 restored=copy.deepcopy(partial);restored.body[0].value.left.right=copy.deepcopy(inner)
 need(ast.dump(restored)==ast.dump(original),'partial evaluation only substitutes same saved hidden')
 sigmoid=copy.deepcopy(next(n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='sigmoid'))
 need(len(sigmoid.decorator_list)==1 and isinstance(sigmoid.decorator_list[0],ast.Name) and sigmoid.decorator_list[0].id=='staticmethod','original sigmoid static method')
 sigmoid.decorator_list=[];sigmoid_ns=dict(np=np)
 exec(compile(ast.Module(body=[sigmoid],type_ignores=[]),str(root/'joint_deploy.py'),'exec'),sigmoid_ns)
 full_code=compile(captured,str(root/'joint_deploy.py'),'exec');cached_code=compile(partial,str(root/'joint_deploy.py'),'exec')
 identities['head']=dict(raw_sha256=hashlib.sha256(raw).hexdigest(),
  original_AST_sha256=hashlib.sha256(ast.dump(original).encode()).hexdigest(),
  captured_AST_sha256=hashlib.sha256(ast.dump(captured).encode()).hexdigest(),
  cached_partial_AST_sha256=hashlib.sha256(ast.dump(partial).encode()).hexdigest(),
  original_arithmetic_AST_preserved=True,full_Actor_calls=0,full_context_loader=False)
 def baseline(network,pub,mass,bank):
  hidden=[]
  def capture(value):hidden.append(value);return value
  ns=dict(np=np,n=network,pub=pub,mass=mass,bank=bank,capture_hidden=capture)
  exec(full_code,ns);need(len(hidden)==1,'exactly one original hidden');return hidden[0],ns['out']
 def cached_head(network,hidden):
  need(network['w2'].shape==(4,48) and network['w2'].dtype==np.float64 and network['w2'].flags.c_contiguous,'deployed contiguous W2')
  need(network['b2'].shape==(4,) and network['b2'].dtype==np.float64 and network['b2'].flags.c_contiguous,'deployed contiguous b2')
  need(hidden.shape==(48,) and hidden.dtype==np.float64 and hidden.flags.c_contiguous,'same contiguous hidden input')
  ns=dict(np=np,n=network,hidden=hidden);exec(cached_code,ns);return ns['out']
 return SimpleNamespace(public=public['public_features'],baseline=baseline,cached_head=cached_head,
  sigmoid=sigmoid_ns['sigmoid'],Gram_mm=audit['checked_mm'],arithmetic_audit=audit['AUDIT'],source_identity=identities)
