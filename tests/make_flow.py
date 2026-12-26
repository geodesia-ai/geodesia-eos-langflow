"""Runs INSIDE a Langflow image: writes the example flow with Langflow's own code. make_flow.py -> stdout"""
import json,sys
from importlib.metadata import version
try: from lfx.custom.eval import eval_custom_component_code; from lfx.components.input_output import ChatInput,ChatOutput; from lfx.graph import Graph
except ImportError: from langflow.custom.eval import eval_custom_component_code; from langflow.components.input_output import ChatInput,ChatOutput; from langflow.graph import Graph
code=open("/plugin/geodesia_eos/answer_check.py").read(); C=eval_custom_component_code(code)
i=ChatInput(_id="ChatInput-eos01"); e=C(_code=code,_id="GeodesiaEOSAnswerCheck-eos01"); o=ChatOutput(_id="ChatOutput-eos01")
e.set(question=i.message_response); o.set(input_value=e.checked_answer)
D="Checks an AI answer against its sources, sentence by sentence, with Geodesia EOS. Returns the text that can be given to the person and a report."
f=Graph(i,o).dump(name="geodesia_eos_answer_check",description=D); f["last_tested_version"]=version("langflow") ; f["is_component"]=False
for k,n in enumerate(f["data"]["nodes"]):
    n["position"]={"x":420*k,"y":0}; d=n["data"]
    if d["type"]=="ChatInput": d["node"]["description"]='One JSON text: {"question": "the question", "answer": "the answer to check", "documents": [{"title": "document name", "text": "the passage used"}]}'
    if d["type"]=="ChatOutput": d["node"]["description"]="The checked answer, followed by the report."
print("=====FLOW"); print(json.dumps(f,indent=1,ensure_ascii=False))
