import base64
import hashlib
import json
import os
import re
import time
import uuid
from datetime import datetime, timezone

import httpx
from langflow.custom import Component
from langflow.io import FileInput, HandleInput, IntInput, MessageTextInput, Output, SecretStrInput
from langflow.schema import Data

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


ORIGINALS = {".pdf": "pdf", ".html": "html", ".htm": "html", ".md": "markdown", ".markdown": "markdown"}
ORIGINAL_BYTES, WITH_ORIGINAL, ALONE = 11_000_000, 2000, 200                   # the largest file of one call; pieces in the call that carries the file; pieces in the others


def original_of(name, x):
    """A path or the bytes of a file -> ({kind, content}, "") as EOS wants it, or (None, why not)."""
    kind = ORIGINALS.get(os.path.splitext(str(name))[1].lower())
    if isinstance(x, (str, os.PathLike)):
        kind = kind or ORIGINALS.get(os.path.splitext(str(x))[1].lower())
        if not kind: return None, "only PDF, HTML and Markdown files are read"
        try:
            if os.path.getsize(x) > ORIGINAL_BYTES: return None, "the file is larger than 11 MB"
            with open(x, "rb") as f: x = f.read()
        except OSError as e: return None, f"the file cannot be read ({type(e).__name__})"
    x = bytes(x)
    if x[:5] == b"%PDF-": kind = "pdf"
    if not kind: return None, "only PDF, HTML and Markdown files are read"
    if len(x) > ORIGINAL_BYTES: return None, "the file is larger than 11 MB"
    if not x.strip(): return None, "the file is empty"
    return {"kind": kind, "content": base64.b64encode(x).decode() if kind == "pdf" else x.decode("utf-8", "replace")}, ""


def said_of_file(a):
    """What EOS read of a file, in words. What it could not read is said first."""
    n = lambda k: a[k] if isinstance(a.get(k), int) else len(a.get(k) or [])
    bad = [f"{n(k)} {w}" for k, w in (("unread_pages", "pages not read"), ("pages_with_unread_tables", "pages with a table not read"), ("unreadable_cells", "table cells not readable"), ("coarse_pages", "pages scanned below 140 dpi: check their numbers")) if n(k)]
    return "headings and tables read from the file" + (f", {n('scanned_pages')} pages are scans" if n("scanned_pages") else "") + (", " + ", ".join(bad) if bad else "") + "."


def file_name(x): return re.split(r"[\\/]", str(x))[-1]


class GeodesiaEOSDocuments(Component):
    display_name = "EOS Load documents"
    description = "Loads whole documents, in order, into the EOS knowledge graph. Use it in the same flow that fills your vector store: EOS then knows the headings above each passage."
    icon = "Network"
    name = "GeodesiaEOSDocuments"

    inputs = [HandleInput(name="documents", display_name="Document Pieces", input_types=DOC_TYPES, is_list=True, required=True, info="All the pieces of each document, in reading order, with file name or title."),
        FileInput(name="original", display_name="Original File", file_types=["pdf", "html", "htm", "md"], info="Optional, for one document at a time: the file the pieces come from. EOS 1.14+ reads headings, pages and tables from it."), *CONNECTION]
    outputs = [Output(name="loaded", display_name="Loaded", method="load")]

    def load(self) -> Data:
        eos, app, D = Eos(self.eos_url, self.eos_api_key, self.timeout), app_name(text_of(self.application)), {}
        n = 0; error = ""; whole = True
        for row in flat(self.documents):                                           # one at a time: the limit of 64 passages is for a check, not for a document
            try: P = documents_of([row])
            except ValueError as e: error = str(e); break
            for d in P:
                i = d.get("source", {}).get("id") or "text-" + hashlib.sha256(d["text"].encode()).hexdigest()[:16]
                D.setdefault(i, {"title": d.get("title") or i, "passages": []})["passages"].append(d["text"])
        files, about, without = {}, {}, {}
        if self.original:
            name = file_name(self.original); mine = list(D) if len(D) == 1 else [i for i, d in D.items() if name in (file_name(i), file_name(d["title"]))]
            if len(mine) == 1:
                try: files[mine[0]] = (name, self.get_full_path(self.original))
                except Exception as e: without[mine[0]] = f"the file cannot be opened ({type(e).__name__})"      # noqa: BLE001 - the text goes alone
            else: without[name] = "no document has this name" if not mine else "more than one document has this name"
        for i, d in D.items():
            if error: break
            put = lambda piece: eos.call("PUT", "/v2/knowledge/documents", {"application": app, "documents": [piece]})
            o, why = original_of(*files[i]) if i in files else (None, ""); k = 0
            if why: without[i] = why
            while k < len(d["passages"]):
                step = WITH_ORIGINAL if o else ALONE
                piece = {"id": i, "title": d["title"], "passages": d["passages"][k:k + step], "append": k > 0, **({"complete": False} if whole and k + step < len(d["passages"]) else {}), **({"original": o} if o else {})}      # the old text stays until the last piece is in
                r, code, msg, field = put(piece)
                if r is None and o and code not in ("eos_unreachable", "invalid_url", "unauthorized", "invalid_api_key", "scope_not_allowed"):
                    without[i] = "EOS before 1.14 does not read files" if code == "unknown_field" and field.endswith("original") else msg; o = None; continue      # again, the pieces alone
                if code == "unknown_field" and piece.pop("complete", None) is False: whole = False; r, _, msg, _ = put(piece)
                if r is None: error = msg; break
                if o: about[i] = (r.get("structures") or {}).get(i) or {}; o = None
                k += step
            if error: break
            n += 1
        self.status = error or f"{n} documents"
        return Data(data={"text": f"{n} of {len(D)} documents in the graph «{app}»." + (f" Stopped: {error}" if error else "") + "".join(f"\n- {i}: " + said_of_file(a) for i, a in about.items()) + "".join(f"\n- {i}: file not used, {w}." for i, w in without.items()), "documents": n, "found": len(D), "complete": bool(D) and not error, "error": error, "application": app, "structures": about, "without_original": without})
