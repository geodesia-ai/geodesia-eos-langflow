import json
import re
import time
import uuid
from datetime import datetime, timezone

import httpx
from langflow.custom import Component
from langflow.io import BoolInput, HandleInput, IntInput, MessageTextInput, Output, SecretStrInput
from langflow.schema import Data
from langflow.schema.message import Message

# Geodesia EOS for Langflow. This file stands alone: Langflow stores the code of a component inside the flow, and watsonx Orchestrate runs it from there.
# EOS alone judges. When EOS cannot be reached the outcome is NOT_VERIFIED, never "verified".
DOC_TYPES = ["Data", "DataFrame", "Message", "JSON", "Table"]
CONNECTION = [
    MessageTextInput(name="eos_url", display_name="EOS address", value="geodesia_EOS_URL", load_from_db=True, required=True, info="Address of your EOS service. Global variable geodesia_EOS_URL, or type the address."),
    SecretStrInput(name="eos_api_key", display_name="EOS key", value="geodesia_EOS_API_KEY", load_from_db=True, required=True, info="Global variable geodesia_EOS_API_KEY."),
    MessageTextInput(name="application", display_name="EOS application name", value="langflow", advanced=True, info="Name of the knowledge graph in EOS: lowercase letters, digits, dot, dash, underscore."),
    IntInput(name="timeout", display_name="Time limit (seconds)", value=100, advanced=True, info="For the whole component. watsonx Orchestrate stops a tool after 120 seconds."),
]


def text_of(x):
    if x is None: return ""
    if isinstance(x, str): return x
    t = getattr(x, "text", None)
    if isinstance(t, str): return t
    t = getattr(x, "data", None)
    return str(t.get("text") or "") if isinstance(t, dict) else str(x)


def day_of(x):
    m = re.match(r"\d{4}-\d{2}-\d{2}(?=$|[T ])", str(x or "").strip())
    try: return datetime.strptime(m[0], "%Y-%m-%d").date().isoformat() if m else ""
    except ValueError: return ""


def flat(x):
    """Data, DataFrame, Message, dict, text, or lists of them -> dicts with a text."""
    if x is None: return []
    if hasattr(x, "to_dict") and hasattr(x, "columns"): return [r for r in x.to_dict(orient="records")]
    if isinstance(x, (list, tuple)): return [r for y in x for r in flat(y)]
    if not isinstance(x, (str, dict)) and isinstance(getattr(x, "data", None), dict):
        d = dict(x.data); t = getattr(x, "text", None)
        if isinstance(t, str) and t.strip(): d["text"] = t
        x = d
    if isinstance(x, dict):
        for k in ("results", "result", "documents", "passages"):
            if isinstance(x.get(k), list): return flat(x[k])
        return [x]
    t = text_of(x).strip()
    if t[:1] in ("[", "{"):
        try: return flat(json.loads(t))
        except ValueError: pass
    return [{"text": t}] if t else []


def documents_of(x):
    """The passages in the form EOS reads, with title, source and dates when the retriever gives them; identical ones once."""
    out, seen = [], set()
    for d in flat(x):
        t = next((d[k] for k in ("text", "page_content", "content", "chunk") if isinstance(d.get(k), str) and d[k].strip()), "")
        if not t: continue
        e = d["source"] if isinstance(d.get("source"), dict) else {}                                      # a passage already in the form EOS reads
        m = {"source_id": e.get("id"), "version": e.get("version"), "published_at": e.get("published_at"), **(d["metadata"] if isinstance(d.get("metadata"), dict) else {}), **{k: v for k, v in d.items() if k != "metadata"}}
        m = {str(k).strip().lower().replace(" ", "_").replace("-", "_"): v for k, v in m.items() if isinstance(v, (str, int)) and not isinstance(v, bool) and str(v).strip()}
        first = lambda *K: next((str(m[k]).strip() for k in K if k in m), "")
        path = first("file_path", "source", "file_name", "filename", "url")
        name = first("title", "document_title", "document_name") or (path if "://" in path else re.split(r"[\\/]", path)[-1])
        r, s = {"text": t}, {}
        if name: r["title"] = name[:512]
        if first("label", "section", "heading"): r["label"] = first("label", "section", "heading")[:200]
        a, b = day_of(first("valid_from")), day_of(first("valid_to"))
        if not (a and b and a > b): r.update({k: v for k, v in (("valid_from", a), ("valid_to", b)) if v})
        i = first("source_id", "document_id") or path or name
        for k, v in (("id", i[:256]), ("version", first("version")[:128]), ("published_at", day_of(first("published_at", "date")))):
            if v: s[k] = v
        if s: r["source"] = s
        h = json.dumps(r, sort_keys=True)
        if h not in seen: seen.add(h); out.append(r)
    if len(out) > 64: raise ValueError("more than 64 passages: give EOS only the passages used for the answer")
    if sum(len(d["text"]) for d in out) > 1_500_000: raise ValueError("the passages exceed 1,500,000 characters")
    return out


def app_name(x):
    a = str(x or "").strip().lower(); return a if re.fullmatch(r"[a-z0-9._-]{1,64}", a) else "langflow"


class Eos:
    """HTTP client. Never raises for the network or the service: returns (reply or None, error code, message, field)."""

    def __init__(self, url, key, seconds):
        u = text_of(url).strip().rstrip("/"); self.url = u if "://" in u or not u else "http://" + u
        self.key = str(key.get_secret_value() if hasattr(key, "get_secret_value") else key or "").strip(); self.end = time.monotonic() + max(5, min(600, int(seconds or 100)))

    def left(self): return self.end - time.monotonic()

    def call(self, method, path, body=None, params=None, limit=None):
        if not re.match(r"https?://[^/\s@]+(/[^\s?#]*)?$", self.url): return None, "invalid_url", "the EOS URL is missing or not valid: set the global variable geodesia_EOS_URL", ""
        head, last = {"X-Request-Id": "langflow-" + uuid.uuid4().hex, **({"Authorization": "Bearer " + self.key} if self.key else {})}, (None, "eos_timeout", "EOS did not reply in time", "")
        for n in range(6):
            s = min(self.left(), limit or 1e9)
            if s < 1: return last
            try: r = httpx.request(method, self.url + path, json=body, params=params, headers=head, timeout=httpx.Timeout(s, connect=min(8, s)), follow_redirects=False)
            except httpx.TimeoutException: return None, "eos_timeout", "EOS did not reply in time", ""
            except (httpx.HTTPError, httpx.InvalidURL, OSError, ValueError) as e: return None, "eos_unreachable", f"EOS cannot be reached ({type(e).__name__})", ""
            try: d = r.json()
            except ValueError: d = None
            if r.status_code == 200: return (d, "", "", "") if isinstance(d, dict) else (None, "eos_malformed", "EOS sent an unreadable reply", "")
            e = d.get("error") if isinstance(d, dict) else None; e = e if isinstance(e, dict) else {}
            msg = str(e.get("message") or f"EOS replied with code {r.status_code}")[:300]
            last = (None, str(e.get("code") or f"http_{r.status_code}")[:80], msg.replace(self.key, "***") if self.key else msg, str(e.get("param") or "")[:80])
            if r.status_code not in (429, 503): return last
            time.sleep(max(0, min(1 + n, self.left() - 1)))                      # EOS is full: wait for a seat
        return last

    def evaluate(self, body):
        """An option this EOS does not have is dropped and declared, never in silence. -> (evaluation or None, code, message, options dropped)"""
        body, off = dict(body), []
        if not body.get("documents"): return None, "no_documents", "No documents: without sources there is nothing to check against.", off
        while True:
            d, code, msg, field = self.call("POST", "/v2/evaluate", body)
            if d is not None:
                ok = d.get("object") == "eos.evaluation" and isinstance(d.get("recommendation"), dict) and isinstance(d["recommendation"].get("action"), str)
                return (d, "", "", off) if ok else (None, "eos_malformed", "the EOS evaluation does not have the expected shape", off)
            part, k = field.split(".")[0], None
            if part == "reading" and "reading" in body:
                k = next((x for x in ("depth", "question_scope") if x in body["reading"]), "reading")
                if k != "reading": body["reading"] = {a: b for a, b in body["reading"].items() if a != k}
                else: body.pop("reading")
            elif code in ("module_not_available", "store_disabled"):
                k = next((x for x in ("receipt", "knowledge") if x in body and (part or x) == x), None)
                if k: body.pop(k)
            if not k: return None, code, msg, off
            off.append("think_deeper" if k == "depth" else k)


def clean(x, n=600):
    """Text from outside, harmless inside Markdown."""
    return re.sub(r"([\\`*_\[\]<>|#~])", r"\\\1", " ".join(str(x or "").split())[:n])


BAD_DATE = "the date is not valid: write it as YYYY-MM-DD."


def today(): return datetime.now(timezone.utc).date().isoformat()


def request_for(question, docs, answer, app, as_of, deeper=False, turn=0):
    b = {"question": question, "documents": docs, "as_of": day_of(as_of) or today(), "output": {"detail": "full", "evidence": True}, "round": turn, "max_rounds": 2, "knowledge": {"application": app, "mode": "private_stateful"}, "receipt": {"return": True, "store": True}}
    if answer.strip(): b["modules"] = {"queries": "off"}  # queries: when the passages are not enough EOS also writes new searches, which take longer than the judgement. check_context gives them, before the answer
    if answer.strip(): b["answer"] = answer; b["reading"] = {"named_source": "graph", "question_scope": "on", **({"depth": "deep"} if deeper else {})}
    return b


def gaps_of(d):
    """What is missing and the searches EOS suggests."""
    dic, lst = lambda x: x if isinstance(x, dict) else {}, lambda x: x if isinstance(x, list) else []
    f, r = dic(d.get("sufficiency")), dic(d.get("remediation"))
    miss = [x for x in lst(f.get("missing_facts")) if isinstance(x, str)] or [str(x.get("text") or "") for x in map(dic, lst(f.get("requirements"))) if x.get("supported") is False]
    return [x for x in miss if x.strip()], [str(x["text"]) for x in map(dic, lst(r.get("queries"))) if str(x.get("text") or "").strip()]


REASONS = {"off_topic": "off topic", "duplicate": "repeated", "hidden_instruction": "hidden instructions"}


class GeodesiaEOSContextCheck(Component):
    display_name = "EOS Check the context"
    description = "Before answering: are the passages enough, what is missing, are there hidden instructions? Takes out the passages that are repeated or carry hidden instructions, and adds the nearest passages of the knowledge graph."
    icon = "SearchCheck"
    name = "GeodesiaEOSContextCheck"

    inputs = [
        MessageTextInput(name="question", display_name="Question", required=True),
        HandleInput(name="documents", display_name="Documents", input_types=DOC_TYPES, is_list=True, required=True),
        BoolInput(name="eos_on", display_name="EOS – Epistemic Operating System", value=True, info="On = EOS checks. Off = EOS is not called and nothing is checked."),
        MessageTextInput(name="as_of", display_name="Evaluate as of (YYYY-MM-DD)", advanced=True, info="Empty = today."),
        *CONNECTION,
    ]
    outputs = [
        Output(name="passages", display_name="Passages", method="passages"),
        Output(name="context", display_name="Context as Text", method="context"),
        Output(name="result", display_name="Result", method="result"),
    ]

    def _pre_run_setup(self): self._r = None

    @staticmethod
    def _clean(docs, c, r):
        """The passages EOS keeps. Without its word nothing is taken out."""
        n = len(docs); c = c if isinstance(c, dict) else {}; kept, out = c.get("kept"), c.get("removed")
        why = {x["passage"]: str(x.get("reason") or "") for x in out if isinstance(x, dict) and type(x.get("passage")) is int} if isinstance(out, list) else {}
        if not isinstance(kept, list) or not all(type(i) is int for i in kept) or sorted([*kept, *why]) != list(range(n)): return docs              # every passage must be in one of the two lists
        keep = set(kept)
        r["removed"] = [{"title": docs[i].get("title", ""), "text": docs[i]["text"], "reason": why.get(i, "")} for i in range(n) if i not in keep]
        r["context_cleaned"] = c.get("topic_check") in ("read", "read_in_part", "restored", "not_requested"); r["added_from_graph"] = sum(i in keep for i in range(n - r["added_from_graph"], n))
        return [d for i, d in enumerate(docs) if i in keep]

    def _run_check(self):
        if getattr(self, "_r", None): return self._r
        q, eos, app, day = text_of(self.question).strip(), Eos(self.eos_url, self.eos_api_key, self.timeout), app_name(text_of(self.application)), day_of(text_of(self.as_of)) or today()
        r = {"enough": False, "action": "NOT_VERIFIED", "missing": [], "searches": [], "hidden_instructions": False, "instructions_checked": False, "error": "", "message": "", "added_from_graph": 0, "removed": [], "context_cleaned": False, "documents": []}
        if text_of(self.as_of).strip() and not day_of(text_of(self.as_of)): r.update(error="invalid_date", message=BAD_DATE); self._r = r; return r
        try: docs = documents_of(self.documents)
        except ValueError as e: r.update(error="invalid_input", message=str(e)); self._r = r; return r
        if not self.eos_on: r.update(action="OFF", documents=docs, message="EOS is off: nobody checked these passages."); self._r = r; self.status = "off"; return r
        d, code, msg, _ = eos.evaluate(request_for(q, docs, "", app, day))
        if d is None: r.update(error=code, message=msg)
        else:
            f = d.get("sufficiency") if isinstance(d.get("sufficiency"), dict) else {}; a = d["recommendation"]["action"]
            r.update(enough=f.get("status") == "sufficient", action=a if a in ("ACCEPT", "RETRIEVE", "REGENERATE", "VERIFY", "REVIEW", "ABSTAIN") else "REVIEW", **dict(zip(("missing", "searches"), gaps_of(d))))
        if d is not None and not r["enough"] and docs:
            ids = list(dict.fromkeys(x["source"]["id"] for x in docs if x.get("source", {}).get("id")))[:100]
            g, _, _, _ = eos.call("POST", "/v2/knowledge/facts", {"application": app, "statements": [s[:4000] for s in dict.fromkeys(r["missing"][:6] + r["searches"][:4] + [q]) if s.strip()], "question": q[:20000], "documents": ids, "as_of": day, "limit": 10}, limit=20)
            have = {" ".join(x["text"].split()) for x in docs}
            for x in (g or {}).get("data") or []:
                if isinstance(x, dict) and x.get("text") and " ".join(x["text"].split()) not in have and len(docs) < 64:
                    docs.append({"text": x["text"], "title": str(x.get("title") or ""), "source": {"id": str(x.get("document") or "graph")}}); r["added_from_graph"] += 1
        if docs:
            P = [{"text": x["text"], "id": i, **{k: x[k] for k in ("title", "label", "valid_from", "valid_to") if k in x}} for i, x in enumerate(docs)]
            body = {"question": q, "passages": P, "options": {"injection_scan": True, "check_versions": True, "max_seconds": 20, "as_of": day, "clean_context": True, "completion_queries": False, "engine_readings": False}}
            b, code, _, _ = eos.call("POST", "/v2/before-answer", body, limit=30)
            for x in (("engine_readings",), ("clean_context", "completion_queries")):                 # EOS before 1.15.5: slower, same outcome; before 1.12: nothing is taken out
                if code != "unknown_option": break
                for y in x: del body["options"][y]
                b, code, _, _ = eos.call("POST", "/v2/before-answer", body, limit=30)
            if b is not None and isinstance(b.get("properties"), dict):
                c = b["properties"].get("clean"); E = c.get("evidence") if isinstance(c, dict) else None
                r.update(instructions_checked=True, hidden_instructions=any(isinstance(x, dict) and str(x.get("check")).startswith("injected_instruction") for x in E or []))
                docs = self._clean(docs, b.get("clean_context"), r)
        r["documents"] = docs; self._r = r; self.status = "enough" if r["enough"] else r["error"] or "information is missing"; return r

    def passages(self) -> list[Data]:
        return [Data(data={"text": d["text"], "title": d.get("title", ""), "source_id": d.get("source", {}).get("id", ""), **{k: d[k] for k in ("label", "valid_from", "valid_to") if k in d}, **{k: v for k, v in d.get("source", {}).items() if k in ("version", "published_at")}}) for d in self._run_check()["documents"]]

    def context(self) -> Message:
        return Message(text="\n\n".join(f"[{i}] {d.get('title', '')}\n{d['text']}" for i, d in enumerate(self._run_check()["documents"], 1)))

    def result(self) -> Data:
        r = self._run_check()
        if r["action"] == "OFF": return Data(data={**{k: v for k, v in r.items() if k != "documents"}, "text": r["message"]})
        t = "The sources are enough to answer." if r["enough"] else f"Not verified: {r['message']}" if r["error"] else "Information is missing."
        n = len(r["removed"]); t += f"\n{n} passage{'s' * (n > 1)} taken out of the context: {', '.join(REASONS.get(x, x) for x in dict.fromkeys(y['reason'] for y in r['removed']))}." if n else ""
        t += "".join("\n- " + x for x in r["missing"][:6]) + ("\nHidden instructions were found in the documents." if r["hidden_instructions"] else "" if r["instructions_checked"] else "\nThe search for hidden instructions did not run.")
        return Data(data={**{k: v for k, v in r.items() if k != "documents"}, "text": t})
