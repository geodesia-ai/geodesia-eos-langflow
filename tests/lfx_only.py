"""The ready flow on the bare engine of Langflow (lfx, without Langflow), with the two variables in the environment. Usage: lfx_only.py LFX_COMMAND EOS_URL (key: EOS_KEY)"""
import json,os,subprocess,sys
lfx,url=sys.argv[1:3]; F=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),"flows","geodesia_eos_answer_check.json"); bad=0
E={**os.environ,"geodesia_EOS_URL":url,"geodesia_EOS_API_KEY":os.environ["EOS_KEY"]}
for days,want in ((14,"🟢 **Confirmed**"),(60,"🔴 **Wrong**")):
    q=json.dumps({"question":"How long is the treatment after knee replacement surgery?","answer":f"The recommended duration of treatment is {'10 to 14' if days==14 else 60} days.","documents":[{"title":"Leaflet","text":"Knee replacement surgery\nThe recommended duration of treatment is 10 to 14 days."}]})
    r=subprocess.run([lfx,"run",F,"--input-value",q,"--format","text"],env=E,capture_output=True,text=True,timeout=100); ok=want in r.stdout; bad+=not ok
    print("  ok  " if ok else " FAIL ",want,"" if ok else (r.stdout[-900:],r.stderr[-900:]),flush=True)
print("RESULT",f"{bad} FAILED" if bad else "all passed")
