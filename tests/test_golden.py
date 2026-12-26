"""The texts are the same as in every other Geodesia EOS plugin: golden.json holds fixed EOS replies with the expected view, text and report. No Langflow, no network. Usage: python tests/test_golden.py"""
import json, pathlib, re
Q = pathlib.Path(__file__).parent; src = lambda n: (Q.parent / "src" / f"{n}.py").read_text()
common = "\n".join(l for l in src("common").split("\n") if not re.match(r"from langflow|import langflow", l)); common = re.sub(r"(?ms)^CONNECTION = \[.*?^\]\n", "", common)
C = {}; exec(common + "\n" + src("answer_check").split("class GeodesiaEOSAnswerCheck")[0], C)
G = json.loads((Q / "golden.json").read_text())
for g in G:
    v = C["view_of"](g["reply"], *(g.get("error") or ["", ""]), [], g["answer"], g["documents"])
    if g["name"] == "off": v["action"] = "OFF"
    assert json.loads(json.dumps(v)) == g["view"], g["name"]; assert C["report"](v) == g["report"], g["name"]
    assert g["name"] == "off" or C["delivery"](v) == g["text"], g["name"]
print(len(G), "cases, all passed")
