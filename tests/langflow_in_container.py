"""Runs INSIDE a Langflow image: the components are read exactly as Langflow and watsonx Orchestrate do (from source code), against a real EOS."""
import asyncio,json,os,sys
from importlib.metadata import version
def v(p):
    try: return version(p)
    except Exception: return "-"
print("langflow",v("langflow"),v("langflow-base"),"lfx",v("lfx"))
try: from lfx.custom.utils import build_custom_component_template; from lfx.custom.eval import eval_custom_component_code; from lfx.custom.custom_component.component import Component
except ImportError: from langflow.custom.utils import build_custom_component_template; from langflow.custom.eval import eval_custom_component_code; from langflow.custom import Component
from langflow.schema import Data
from langflow.schema.dataframe import DataFrame
from langflow.schema.message import Message
U,K=os.environ["EOS_URL"],os.environ["EOS_KEY"]; P="/plugin/geodesia_eos/"; X={}; bad=0
def ok(n,c,info=""):
    global bad; bad+=not c; print("  ok  " if c else " FAIL ",n,info if not c else "",flush=True)
for f in ("answer_check","context_check","documents","prompt_fix","memory","status"):
    code=open(P+f+".py").read(); t,_=build_custom_component_template(Component(_code=code)); X[f]=(eval_custom_component_code(code)); ok("template "+f,t["template"]["eos_api_key"]["password"] and t["template"]["eos_url"]["load_from_db"] and len(t["outputs"])>0,str(t)[:300])
    if f=="answer_check": ok("switches and model input",t["template"]["eos_on"]["value"] is True and t["template"]["think_deeper"]["value"] is False and t["template"]["model"]["input_types"]==["LanguageModel"])
def mk(f,**k):
    c=X[f](_user_id="u",_id="x"); c.set(eos_url=U,eos_api_key=K,application=APP,**{"timeout":100,**k}); return c
def go(c): r,_=asyncio.run(c._build_results()) if hasattr(c,"_build_results") else (c.build_results(),None); return r
APP="langflow-prova"
T=["Extended warranty terms.\nHip replacement surgery\nThe recommended duration of treatment is 32 to 38 days.","Knee replacement surgery\nThe recommended duration of treatment is 10 to 14 days.\nThe dose is 2.5 mg twice a day."]
D=[Data(data={"text":x,"file_path":"/data/leaflet.pdf"}) for x in T]
class M:                                                                      # a language model that corrects
    n=0
    def invoke(self,p): M.n+=1; M.p=p; return type("R",(),{"content":"The recommended duration of treatment is 10 to 14 days."})()
r=go(mk("documents",documents=D)); ok("documents loaded",r["loaded"].data["complete"] and r["loaded"].data["documents"]==1,r["loaded"].data)
Q="How long is the treatment after knee replacement surgery?"
r=go(mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 10 to 14 days.")); e=r["evaluation"].data; ok("true answer supported",e["sentences"][0]["status"]=="verified",e); print("     ",r["checked_answer"].text[:260].replace("\n"," | "))
r=go(mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 60 days.")); e=r["evaluation"].data; ok("false answer stopped",not e["deliverable"] and e["sentences"][0]["status"]!="verified" and "60 days" not in r["checked_answer"].text.split("\n---\n")[0],e); ok("source quoted or no quote",isinstance(e["sentences"][0]["source"],str)); print("     ",r["checked_answer"].text[:500].replace("\n"," | "))
r=go(mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 60 days.",model=M())); e=r["evaluation"].data; ok("rewritten once and checked again",M.n==1 and e.get("rewritten") and "10 to 14" in e["answer"] and e["sentences"][0]["status"]=="verified",e)
r=go(mk("answer_check",question="How long is the treatment after hip replacement surgery?",documents=D,answer="The recommended duration of treatment is 10 to 14 days.",think_deeper=True)); e=r["evaluation"].data; ok("think deeper reads (not switched off)","think_deeper" not in e["options_off"],e); print("      other case:",e["action"],e["sentences"][0]["status"],e["sentences"][0]["note"][:160])
r=go(mk("answer_check",question=Q,documents=D,answer="Any text.",eos_on=False)); ok("off: not called, declared",r["evaluation"].data["action"]=="OFF" and r["checked_answer"].text.startswith("Any text.") and "nobody checked" in r["checked_answer"].text)
r=go(mk("answer_check",question=Q,documents=DataFrame([{"text":T[1],"title":"Leaflet"}]),answer="The recommended duration of treatment is 10 to 14 days.",show_report=False)); ok("DataFrame / Table input",r["evaluation"].data["verified"] and "####" not in r["checked_answer"].text,r["evaluation"].data)
c=mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 10 to 14 days."); c.set(eos_url="http://127.0.0.1:9"); r=go(c); ok("EOS unreachable = NOT_VERIFIED",r["evaluation"].data["action"]=="NOT_VERIFIED" and not r["evaluation"].data["deliverable"] and "not verified" in r["checked_answer"].text)
c=mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 10 to 14 days."); c.set(eos_api_key="wrong-key-123"); r=go(c); ok("wrong key = NOT_VERIFIED, key not shown",r["evaluation"].data["action"]=="NOT_VERIFIED" and "wrong-key-123" not in str(r))
r=go(mk("context_check",question="What is the price of the medicine?",documents=D)); e=r["result"].data; ok("context: not enough",e["verified"] if "verified" in e else not e["enough"] and not e["error"],e); ok("context: instructions checked",e["instructions_checked"],e); ok("context: passages kept",len(r["passages"])>=1); print("     ",e["text"][:200].replace("\n"," | "),e["searches"][:2])
r=go(mk("context_check",question=Q,documents=[*(D if isinstance(D,list) else [D]),Data(data={"text":"Visitors can park behind the building. The car park closes at 8 pm.","title":"Parking"}),Data(data={**(D if isinstance(D,list) else [D])[0].data,"version":"2"})])); e=r["result"].data; ok("context: text repeated by another version of the file taken out, off topic one kept (EOS 1.12)",e["context_cleaned"] and len(e["removed"])==1 and "car park" in r["context"].text and "10 to 14 days" in r["context"].text and r["passages"],e)
r=go(mk("context_check",question="x",documents=D,eos_on=False)); ok("context: off, declared",r["result"].data["action"]=="OFF" and len(r["passages"])>=1 and "nobody checked" in r["result"].data["text"],r["result"].data)
r=go(mk("prompt_fix",prompt_template="Answer from the documents.\n[[CONTEXT]]",documents=D,answer="The recommended duration of treatment is 60 days.")); e=r["details"].data; ok("prompt corrected",e["verified"] and e["modified"] and "Knee replacement" in e["text"] and "60 days" in e["text"],e)
r=go(mk("status")); ok("status",r["result"].data["ready"],r["result"].data)
for w in ("Conflicts","Proposals","History","Reviews to do"): r=go(mk("memory",what=w)); ok("memory: "+w,not r["result"].data["error"],r["result"].data)
r=go(mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 10 to 14 days.")); i=r["evaluation"].data["evaluation_id"]; r=go(mk("memory",what="Signed receipt",evaluation_id=i)); ok("receipt intact and signed",r["result"].data.get("intact") and r["result"].data.get("valid_signature"),r["result"].data)
if "online" in sys.argv: r=go(mk("answer_check",question="What is the capital of France?",documents=[Data(data={"text":"Paris is the capital of France."})],answer="Paris is the capital of France.",online_check=True)); o=r["evaluation"].data["online"]; ok("online check answered",not o.get("error"),o); print("     ",str(o)[:300])
import json as J
r=go(mk("answer_check",question=J.dumps({"question":Q,"answer":"The recommended duration of treatment is 60 days.","documents":[{"title":"Leaflet","text":x} for x in T]}))); e=r["evaluation"].data; ok("one JSON text, as watsonx sends it",e["verified"] and e["sentences"][0]["status"]!="verified",e)
r=go(mk("answer_check",question="Hello")); ok("no answer = NOT_VERIFIED, explained",r["evaluation"].data["error"]=="answer_required")
try:
    from langchain_openai import ChatOpenAI
    m=ChatOpenAI(model="qwen3-4b",base_url="http://eos-llm:8000/v1",api_key="x",temperature=0,timeout=40); r=go(mk("answer_check",question=Q,documents=D,answer="The recommended duration of treatment is 60 days.",model=m)); e=r["evaluation"].data; ok("real language model rewrites",bool(e.get("rewritten")) and "60 days" not in e["answer"],e); print("     ",e["action"],e["answer"][:200])
except ImportError: print("  --   langchain_openai not in this image")
print("RESULT",("%d FAILED"%bad) if bad else "all passed"); sys.exit(bool(bad))
