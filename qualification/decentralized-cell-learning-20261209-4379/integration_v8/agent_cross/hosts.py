"""Adapters for actual offline OpenAI Runner and LangGraph StateGraph+ToolNode."""
from evidence import *
from agents import Agent,Runner,RunConfig,RunHooks,Model,ModelResponse,Usage,function_tool
from agents.tool_context import ToolContext
from openai.types.responses import ResponseFunctionToolCall
from langgraph.prebuilt import ToolNode,ToolRuntime
from langgraph.graph import StateGraph,MessagesState,START,END
from langgraph.types import interrupt,Command
from langgraph.checkpoint.memory import InMemorySaver
from langchain_core.tools import tool as lc_tool
from langchain_core.callbacks.base import AsyncCallbackHandler
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.outputs import ChatGeneration,ChatResult
from langchain_core.messages import HumanMessage,AIMessage,ToolMessage
from importlib.metadata import version

def provenance():
    verify_source()
    root=Path(sys.modules['langgraph.types'].__file__).parent.parent
    pins={
      'langgraph/graph/state.py':'f26b944b3f4b8a2244ca89820ea2bc6b5050f177da155774b8258ae1198effb4',
      'langgraph/prebuilt/tool_node.py':'342b650b97c0a996661324564087625ed901f622ccd1b3c3d7eab33f24214267',
      'langgraph/types.py':'4b23ace6dc0fa64f1d3c13f085d5ad0bb5a641f45518e0a87e8b2c6e42bdffeb',
      'langchain_core/tools/base.py':'c9d21c49588f4c56cc5cbc03aed9acc19aa8d33a33c041aeeaf3c6e04bf96f3b',
      'langchain_core/callbacks/base.py':'50f6eaad2e32b59addf1e38718642da97ff2b75c02ac1f1af3fd96768fd32243'}
    for f,h in pins.items():need(sha256((root/f).read_bytes()).hexdigest()==h,'LangGraph pin')
    return {k:version(k) for k in ('openai-agents','langgraph','langgraph-prebuilt','langchain-core')}

class OHooks(RunHooks):
    def __init__(self,o):self.o=o
    async def on_llm_start(self,context,agent,system_prompt,input_items):
        if self.o.code is not None and not self.o.approve:return
        self.o.before(input_items[0]['content'])
    async def on_llm_end(self,context,agent,response):
        if response.output[0].type=='message':return
        a,=response.output
        self.o.proposal(a.name,json.loads(a.arguments),a.call_id)
    async def on_tool_start(self,context,agent,tool):
        self.o.start(tool.name,json.loads(context.tool_arguments),context.tool_call_id,context.tool_call_id)
    async def on_tool_end(self,context,agent,tool,result):
        self.o.end(context.tool_call_id,context.tool_call_id,result,error='failure' in json.loads(result))

class OModel(Model):
    def __init__(self,o):self.o=o
    async def get_response(self,**kw):
        if self.o.code is not None and not self.o.approve:
            from openai.types.responses import ResponseOutputMessage,ResponseOutputText
            item=ResponseOutputMessage(id='done',type='message',role='assistant',status='completed',
                       content=[ResponseOutputText(type='output_text',annotations=[],text='0')])
        else:
            k=self.o.model(kw['input'][0]['content'],[x.name for x in kw['tools']])
            item=ResponseFunctionToolCall(name=k,arguments=json.dumps({'v':self.o.s}),
                      call_id=self.o.wire,type='function_call')
        return ModelResponse(output=[item],usage=Usage(),response_id=None)
    def stream_response(self,*a,**kw):raise NotImplementedError('non-streaming only')

def otool(o,name):
    def failed(ctx,exc):
        if not isinstance(exc,Failed):raise exc
        return json.dumps({'failure':True})
    @function_tool(name_override=name,description_override='Synthetic register operation.',
                   needs_approval=True,failure_error_function=failed,use_docstring_info=False)
    async def operation(context:ToolContext,v:int)->str:
        return await o.run(name,v,context.tool_call_id)
    return operation

async def openai(o):
    a=Agent(name='offline',tools=[otool(o,k) for k in OPS],model=OModel(o),
            tool_use_behavior='stop_on_first_tool')
    kw=dict(hooks=OHooks(o),run_config=RunConfig(tracing_disabled=True,trace_include_sensitive_data=False))
    r=await Runner.run(a,o.query(),**kw)
    question,=r.interruptions
    need(question.raw_item.call_id==o.wire and question.name==o.code,'approval mapping')
    o.pause()
    state=r.to_state()
    if o.approve:state.approve(question)
    else:state.reject(question)
    o.decide()
    result=await Runner.run(a,state,**kw)
    need(not result.interruptions,'SDK not resumed')
    o.finish()
    return o

class LHooks(AsyncCallbackHandler):
    raise_error=True
    def __init__(self,o):self.o=o
    async def on_chat_model_start(self,serialized,messages,*,run_id,**kw):
        self.model_id=run_id
        self.o.before(messages[0][0].content)
    async def on_llm_end(self,response,*,run_id,**kw):
        need(self.model_id==run_id,'model completion reference')
        q,=response.generations[0][0].message.tool_calls
        self.o.proposal(q['name'],q['args'],q['id'])
    async def on_tool_start(self,serialized,input_str,*,run_id,**kw):
        self.o.start(serialized['name'],kw['inputs'],kw['tool_call_id'],run_id)
    async def on_tool_end(self,output,*,run_id,**kw):
        need(isinstance(output,ToolMessage),'ToolMessage required')
        self.o.end(run_id,output.tool_call_id,output.content)
    async def on_tool_error(self,error,*,run_id,**kw):
        need(isinstance(error,Failed),'expected controlled failure')
        self.o.end(run_id,self.o.wire,error=True)

class Chat(BaseChatModel):
    context:object
    names:tuple
    @property
    def _llm_type(self):return 'offline-register'
    def _generate(self,messages,stop=None,run_manager=None,**kw):
        o=self.context
        k=o.model(messages[0].content,self.names)
        out=AIMessage(content='',tool_calls=[dict(name=k,args={'v':o.s},id=o.wire,type='tool_call')])
        return ChatResult(generations=[ChatGeneration(message=out)])

def ltool(o,name):
    @lc_tool(name,description='Synthetic register operation.')
    async def operation(v:int,runtime:ToolRuntime)->str:
        return await o.run(name,v,runtime.tool_call_id)
    return operation

async def langgraph(o):
    tools=ToolNode([ltool(o,k) for k in OPS],handle_tool_errors=(Failed,))
    chat=Chat(context=o,names=tuple(tools.tools_by_name))
    async def model(s):
        return dict(messages=[await chat.ainvoke(s['messages'])])
    def gate(s):
        item,=s['messages'][-1].tool_calls
        need(item['id']==o.wire and item['name']==o.code,'interruption mapping')
        yes=interrupt(dict(pending=1))
        need(type(yes)==bool and yes==o.approve,'approval signal')
        return Command(goto='tool' if yes else END)
    g=StateGraph(MessagesState)
    g.add_node('model',model)
    g.add_node('approval',gate)
    g.add_node('tool',tools)
    g.add_edge(START,'model')
    g.add_edge('model','approval')
    g.add_edge('tool',END)
    app=g.compile(checkpointer=InMemorySaver())
    cfg={'configurable':{'thread_id':uuid4().hex},'callbacks':[LHooks(o)]}
    r=await app.ainvoke({'messages':[HumanMessage(content=o.query())]},cfg)
    need(len(r['__interrupt__'])==1,'native interruption')
    o.pause()
    o.decide()
    result=await app.ainvoke(Command(resume=o.approve),cfg)
    need(not result.get('__interrupt__'),'resume')
    if o.approve:
        last=result['messages'][-1]
        need(isinstance(last,ToolMessage) and last.tool_call_id==o.wire and
             (last.status=='error')==o.failure,'ToolNode final evidence')
    o.finish()
    return o

async def submit(o):
    return await (openai(o) if o.host=='O' else langgraph(o))
