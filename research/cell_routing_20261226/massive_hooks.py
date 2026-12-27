"""Host-owned menu observer. A fresh instance is bound to one offline SDK runner invocation."""
import json

from massive_panel import require


def watch(agent,tool,groups):
    from agents import RunHooks
    class Trace(RunHooks):
        def __init__(self):
            super().__init__()
            self.seq = []
            self.service = None
            self.intent = None
            self.bad = False

        def note(self,a,kind,check=None):
            if self.bad:
                return
            try:
                require(a is agent and len(self.seq)<10,"binding")
                if check is not None:
                    check()
                self.seq.append(kind)
            except Exception:
                self.bad = True

        async def on_agent_start(self,context,a):
            self.note(a,"begin")

        async def on_llm_start(self,context,a,system_prompt,input_items):
            self.note(a,"input")

        async def on_llm_end(self,context,a,response):
            def parse():
                item, = response.output
                if self.service is None:
                    require(item.type=="function_call" and item.name==tool.name and
                            item.status in (None,"completed"),"tool")
                    arg = json.loads(item.arguments)
                    require(set(arg)=={"service"} and type(arg["service"]) is int and
                            0<=arg["service"]<len(groups),"argument")
                    self.service = arg["service"]
                else:
                    require(item.type=="message" and item.role=="assistant" and
                            item.status=="completed","response")
                    text, = item.content
                    require(text.type=="output_text" and text.text in
                            {str(v) for v in groups[self.service]},"result")
                    self.intent = int(text.text)
            self.note(a,"output",parse)

        async def on_tool_start(self,context,a,current):
            self.note(a,"call",lambda:require(current is tool,"owner"))

        async def on_tool_end(self,context,a,current,result):
            def verify():
                require(current is tool and self.service is not None and
                        json.loads(result)==dict(service=self.service,menu=groups[self.service]),"menu")
            self.note(a,"return",verify)

        async def on_agent_end(self,context,a,output):
            self.note(a,"end",lambda:require(self.intent is not None and str(self.intent)==output,"end"))

        async def on_handoff(self,context,from_agent,to_agent):
            self.bad = True

        def finish(self,run):
            ok = (not self.bad and not run.interruptions and self.seq==
                  ["begin","input","output","call","return","input","output","end"] and
                  self.service is not None and self.intent is not None and run.final_output==str(self.intent))
            self.bad = True
            require(ok,"observer")
            return self.service,self.intent
    return Trace()
