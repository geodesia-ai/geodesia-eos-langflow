"""The links between the nodes as the visual editor writes them (Graph.dump leaves them out). Usage: finish_flow.py FILE"""
import json,sys
p=sys.argv[1]; f=json.load(open(p)); H=lambda h:json.dumps(h,sort_keys=True,separators=(",",":"),ensure_ascii=False).replace('"',"œ")
if f.get("endpoint_name")=="None": f["endpoint_name"]=None
for e in f["data"]["edges"]:
    a,b=H(e["data"]["sourceHandle"]),H(e["data"]["targetHandle"]); e.update(sourceHandle=a,targetHandle=b,id=f"reactflow__edge-{e['source']}{a}-{e['target']}{b}",animated=False,className="",selected=False)
X={"ChatInput-eos01":0,"GeodesiaEOSAnswerCheck-eos01":450,"ChatOutput-eos01":900}
for n in f["data"]["nodes"]: n.update(position={"x":X[n["id"]],"y":0},type=n.get("type") or "genericNode")
for n in f["data"]["nodes"]:
    for k in ("eos_url","eos_api_key"):
        x=n["data"]["node"]["template"].get(k)
        if x: assert x["value"].startswith("geodesia_EOS_"); x["load_from_db"]=True      # Langflow 1.5 writes false: the global variable would be read as an address
f["data"].setdefault("viewport",{"x":0,"y":0,"zoom":1}); json.dump(f,open(p,"w"),indent=1,ensure_ascii=False)
