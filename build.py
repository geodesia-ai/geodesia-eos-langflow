"""Makes the stand-alone components: src/common.py + each part -> geodesia_eos/*.py. Usage: python build.py [--check]"""
import ast,pathlib,sys
Q=pathlib.Path(__file__).parent; C=(Q/"src/common.py").read_text(); N=["answer_check","context_check","documents","prompt_fix","memory","status"]; bad=[]
def one(n):
    t=C+"\n\n"+(Q/f"src/{n}.py").read_text(); used={x.id for x in ast.walk(ast.parse(t)) if isinstance(x,ast.Name)}; out=[]
    for l in t.split("\n"):                                                       # each file imports only what it uses
        if l.startswith("from langflow.io import "): l="from langflow.io import "+", ".join(x for x in l[24:].split(", ") if x in used)
        elif l.startswith("import ") and l[7:] not in used: continue
        elif l=="from langflow.schema.message import Message" and "Message" not in used: continue
        out.append(l)
    return "\n".join(out)
F={f"{n}.py":one(n) for n in N}
cls={n:next(x.name for x in ast.parse(F[f"{n}.py"]).body if isinstance(x,ast.ClassDef) and x.name.startswith("Geodesia")) for n in N}
F["__init__.py"]="".join(f"from .{n} import {c}\n" for n,c in cls.items())+"\n__all__ = "+repr(sorted(cls.values())).replace("'",'"')+"\n"
for n,t in F.items():
    p=Q/"geodesia_eos"/n
    if "--check" in sys.argv: bad+=[n]*(not p.exists() or p.read_text()!=t)
    else: p.write_text(t)
print("not up to date: "+", ".join(bad) if bad else "ok",*cls.values()); sys.exit(bool(bad))
