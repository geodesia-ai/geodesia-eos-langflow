ACTIONS = {"ACCEPT": "Answer supported by the sources", "FLAG": "Use with caution: EOS accepts it with a flag", "RETRIEVE": "Information is missing: search again", "REGENERATE": "Rewrite the answer: part of it does not hold", "VERIFY": "Verify before using it",
           "REVIEW": "A person needs to check this", "ABSTAIN": "Better not to answer from these sources", "NOT_VERIFIED": "Not verified: EOS gave no judgement", "OFF": "EOS is off: nobody checked this answer."}
ICONS = {"ACCEPT": "✅", "REGENERATE": "⛔", "ABSTAIN": "⛔"}
MARKS = {"verified": "🟢", "blocked": "🔴", "unverified": "🟠"}
ONLINE = {"confirmed": "🟢 **Confirmed online**", "not_confirmed": "🟠 **Not confirmed online**", "no_sources": "⚪ **No pages found**", "not_read": "⚪ **Pages found, not read**", "search_failed": "⚪ **The search did not work**", "search_off": "⚪ **Web search is off**", "found": "🟢 **Reference found**",
          "details_differ": "🟠 **Reference found, but some details differ**", "retracted": "🔴 **Retracted article**", "doi_of_another_work": "🔴 **The DOI leads to another work**", "not_found": "🟠 **Reference not found**", "lookup_failed": "⚪ **Archives not reachable**", "not_sent": "🔒 **Not sent online: it has private data**"}


def cited(s, docs):
    """(words, title) of the source: the literal quote, or the place EOS points at."""
    e = s.get("evidence"); L = [x.get("source") for x in s.get("checks") or [] if isinstance(x, dict)] if s.get("status") == "blocked" else []
    for c in L + (e if isinstance(e, list) else [e]):
        if not isinstance(c, dict): continue
        i, a, b = c.get("document"), c.get("start"), c.get("end"); t = docs[i].get("title", "") if type(i) is int and 0 <= i < len(docs) else ""
        if isinstance(c.get("quote"), str) and c["quote"].strip(): return c["quote"], t
        if all(type(x) is int for x in (i, a, b)) and 0 <= i < len(docs) and 0 <= a < b <= len(docs[i]["text"]): return docs[i]["text"][a:b], t
    return "", ""


def note_of(s):
    """Why the second reading did not confirm the sentence, in EOS's words."""
    k = {"named_source_not_confirmed": "named_source", "named_article_not_confirmed": "named_source", "graph_not_confirmed": "named_source", "question_scope_not_confirmed": "question_scope", "source_order_not_confirmed": "source_order",
         "condition_count_not_confirmed": "conditions", "absence_not_proven": "text_check", "unit_not_in_source": "text_check", "value_of_another_cell": "table_check", "row_of_another_value": "limit_check", "row_not_unique": "limit_check", "another_version_differs": "version_check", "version_not_confirmed": "version_check", "another_value_fits_better": "value_check"}.get(s.get("cause")); x = s.get(k) if k else None
    if not isinstance(x, dict): return ""
    g = x.get("graph"); return str(x.get("message") or (g.get("message") if isinstance(g, dict) else "") or "The second reading did not confirm it.")


def said_of(s, k):
    """The message of EOS beside the sentence: "suggestion" (what the document gives instead) or "exception" (what the source adds)."""
    x = s.get(k); return str(x.get("message") or "") if isinstance(x, dict) else ""


def graph_of(s):
    """(outcome, sentence, title) of the second reading, on the whole document in the graph."""
    n = s.get("named_source"); g = n.get("graph") if isinstance(n, dict) else None; F = g.get("facts") if isinstance(g, dict) else None
    f = F[0] if isinstance(F, list) and F and isinstance(F[0], dict) else {}; o = g.get("outcome") if isinstance(g, dict) else ""
    return (o, str(f.get("fact") or ""), str(f.get("title") or "")) if o in ("confirmed", "not_confirmed") else ("", "", "")


def may_deliver(r, S):
    """(can the answer be given as verified, does this EOS not say it itself). Only the exact values of the contract count: a missing or odd one is a no. An EOS that says nothing about it is never taken for a yes: the report says so."""
    if r.get("action") != "ACCEPT" or r.get("flagged") is not False or r.get("status") != "OK": return False, False
    if "deliverable" in r or "not_deliverable" in r: return r.get("deliverable") is True and r.get("not_deliverable", []) == [], False
    return False, True


def view_of(d, code, msg, off, answer, docs=()):
    """What EOS said, copied: nothing is judged here. An action not known here counts as REVIEW."""
    if d is None: return {"action": "NOT_VERIFIED", "verified": False, "deliverable": False, "limited": False, "error": code, "message": msg, "sentences": [], "missing": [], "searches": [], "sufficiency": {}, "think_deeper": False, "options_off": off, "answer": answer, "safe_answer": "", "not_deliverable": [], "unanswered": [], "not_in_sources": [], "evaluation_id": "", "receipt_id": ""}
    r = d["recommendation"]; a = r["action"] if r["action"] in ("ACCEPT", "RETRIEVE", "REGENERATE", "VERIFY", "REVIEW", "ABSTAIN") else "REVIEW"
    S = [{"text": str(s.get("text") or ""), "status": s["status"] if s.get("status") in MARKS else "unverified", "cause": s.get("cause"), "support": s.get("support"), **dict(zip(("source", "source_title"), cited(s, docs))), "note": note_of(s), "suggestion": said_of(s, "suggestion"), "exception": said_of(s, "exception"), **dict(zip(("graph", "graph_text", "graph_title"), graph_of(s)))} for s in d.get("sentences") or [] if isinstance(s, dict)]
    e, m = d.get("receipt") if isinstance(d.get("receipt"), dict) else {}, d.get("remediation") if isinstance(d.get("remediation"), dict) else {}; x = m.get("safe_answer"); miss, find = gaps_of(d); f = d.get("sufficiency") if isinstance(d.get("sufficiency"), dict) else {}
    P = d.get("question_parts") if isinstance(d.get("question_parts"), dict) else {}; why = [w for w in r.get("not_deliverable") or [] if isinstance(w, str)]
    ok, old = may_deliver(r, S)
    return {"action": a, "verified": True, "deliverable": ok, "limited": old, "error": "", "message": str(r.get("reason") or ""), "sentences": S, "missing": miss, "searches": find, "sufficiency": {k: f.get(k) for k in ("status", "score", "threshold")}, "think_deeper": bool(d.get("depth")), "options_off": off, "answer": answer,
            "safe_answer": str(x.get("text") or "") if isinstance(x, dict) else "", "not_deliverable": why, "unanswered": [str(p.get("message") or p.get("text") or "") for p in P.get("parts") or [] if isinstance(p, dict) and p.get("state") == "unanswered"],
            "not_in_sources": [str(p.get("message") or f"The sources do not answer this part: «{p.get('text') or ''}».") for p in P.get("parts") or [] if isinstance(p, dict) and p.get("state") == "not_in_sources"], "evaluation_id": str(d.get("evaluation_id") or ""), "receipt_id": str(e.get("receipt_id") or "")}


def delivery(v):
    """The text for the person: the whole answer only when EOS accepts it without reserve. What the sources do not say is always written, even beside an accepted answer."""
    gap = "".join("\n\nℹ️ " + x for x in v.get("not_in_sources") or [])
    if v["deliverable"]: return v["answer"] + gap
    if v["limited"]: return f"⚠️ {OLD_EOS}\n\n" + v["answer"] + gap
    if v["action"] == "NOT_VERIFIED": return "⚠️ This answer was not verified: EOS gave no judgement.\n\n" + v["answer"]
    rest = "\n\nNot answered:" + "".join("\n- " + x for x in v["unanswered"]) if v["unanswered"] else ""; rest += gap
    if v["action"] == "ACCEPT" and v["not_deliverable"] and set(v["not_deliverable"]) <= {"question_part_unanswered", "exception_left_out"}:      # every sentence holds, but something is left out
        left = [s["exception"] for s in v["sentences"] if s["exception"]]
        return "⚠️ " + ("This answers only a part of the question." if v["unanswered"] else "This answer leaves out an exception.") + "\n\n" + v["answer"] + ("\n\nLeft out:" + "".join("\n- " + x for x in left) if left else "") + rest
    if v["safe_answer"].strip(): return "I report only what the sources support:\n\n" + v["safe_answer"] + rest
    return "I cannot give a verified answer with the available sources." + "".join("\n- " + x for x in v["missing"][:5]) + gap


def status_line(v):
    """The first line, as in the Dify plugin."""
    if v["action"] == "OFF": return "**Without EOS** · nobody checked this answer"
    if v["action"] == "NOT_VERIFIED": return "**With EOS** · not verified: EOS gave no judgement"
    return "**With EOS** · every sentence checked" + (". Think deeper: the same model read the sentences again in different ways." if v.get("think_deeper") else "")


def sentence_lines(s):
    t = clean(s["text"], 400); d = f" — {clean(s['source_title'], 120)}" if s["source_title"] else ""
    if s["status"] == "verified":
        ok = s["graph"] == "confirmed"; n = s["source_title"] or (s["graph_title"] if ok else "")
        return f"🟢 **Confirmed** — {t}" + (f"  \nFound in: {clean(n, 120)}" if n else "") + (" · checked again on the whole document" if ok else "") + (f"  \n⚠️ {clean(s['exception'], 400)}" if s["exception"] else "")
    hint = f"\n\n💡 {clean(s['suggestion'], 400)}" if s["suggestion"] else ""
    if s["status"] == "blocked":
        return f"🔴 **{ {'contradicts_context': 'Wrong', 'not_in_context': 'Not in the documents found'}.get(s['cause'], 'Stopped')}** — {t}" + (f"\n\n> The document says: «{clean(s['source'], 400)}»{d}" if s["source"] else "") + hint
    return f"🟠 **Not confirmed** — {t}" + (f"  \n{clean(s['note'], 400)}" if s["note"] else "") + (f"\n\n> The whole document says: «{clean(s['graph_text'], 400)}»" + (f" — {clean(s['graph_title'], 120)}" if s["graph_title"] else "") if s["note"] and s["graph_text"] else "") + hint


WHY_NOT = {"required_check_unavailable": "A check that your rules require could not run, so this answer cannot be delivered as verified.",
           "question_not_fully_checked": "The question asks for more things than EOS could check, so this answer cannot be delivered as verified.",
           "table_check_unavailable": "The tables of your documents could not be read for this check, so this answer cannot be delivered as verified."}
OLD_EOS = "This version of EOS does not say whether the answer can be given as verified. Check it, or update EOS."


def report(v):
    """The result for the person, in Markdown: same words, marks and order as the Dify plugin."""
    if v["action"] == "OFF": return status_line(v)
    k = "FLAG" if v["action"] == "ACCEPT" and not v["deliverable"] else v["action"]; r = [status_line(v), f"#### {ICONS.get(k, '⚠️')} {ACTIONS[k]}"]
    if v["error"]: r.append(clean(v["message"], 300) + f" (`{re.sub('[^a-z0-9_]', '', v['error'].lower())}`)")
    if v["verified"] and v["message"] == "not_localized": r.append("The answer does not hold as a whole, for example because it contradicts itself. EOS cannot tell which sentence is wrong.")
    if v["sentences"]: r += [f"**{sum(s['status'] == 'verified' for s in v['sentences'])} of {len(v['sentences'])} sentences confirmed by your documents**"] + [sentence_lines(s) for s in v["sentences"][:12]]
    if v.get("rewritten"): r.append("**What EOS corrected in the first draft**\n\n" + "\n".join(f"- 🔴 {clean(x)}" for x in v["rewritten"]))
    if v["unanswered"]: r.append("**The answer does not cover the whole question**\n\n" + "\n".join("- " + clean(x, 240) for x in v["unanswered"]))
    gaps = v.get("not_in_sources") or []
    if gaps: r.append("**Not in your documents**\n\n" + "\n".join("- " + clean(x, 400) for x in gaps))
    r += [t for k, t in WHY_NOT.items() if k in v["not_deliverable"]] + [OLD_EOS] * bool(v.get("limited"))
    f = v.get("sufficiency") or {}
    if f.get("status") in ("sufficient", "insufficient"):
        r.append(("🟠 **Enough information was found only for a part of the question**" if f["status"] == "sufficient" and gaps else "🟢 **Enough information was found to answer**" if f["status"] == "sufficient" else "🔴 **Not enough information was found to answer**") + (f"  \nrisk that something is missing: {f['score']:.2f}" + (f" (threshold {f['threshold']:.2f})" if isinstance(f.get("threshold"), (int, float)) else "") if isinstance(f.get("score"), (int, float)) else ""))
    if v["missing"]: r.append("**What is missing**\n\n" + "\n".join("- " + clean(x, 240) for x in v["missing"][:4]))
    if v["searches"] and not v["deliverable"]: r.append("**Suggested searches**\n\n" + "\n".join("- " + clean(x, 160) for x in v["searches"][:4]))
    o = v.get("online")
    if o:
        r.append("**Online check**")
        if o.get("error"): r.append("The online check did not finish (" + clean(o["error"], 200) + "). The check on your documents is not affected.")
        r += [f"{ONLINE.get(x['outcome'], '⚪ **No outcome**')} — {clean(x['text'], 300)}" + "".join(f"  \n[{clean(s['site'], 60)}](<{s['url']}>)" for s in x["sites"]) for x in o.get("items", [])]
        if o.get("silent"): r.append("A search engine did not answer (" + clean(", ".join(o["silent"]), 200) + "): fewer pages were read.")
        if o.get("sent"): r.append("**What was sent online**\n\n" + "\n".join("- " + clean(x, 300) for x in o["sent"]))
        r.append("*A second look on the web. It never changes the check on your documents; not found does not mean false.*")
    if v["options_off"]: r.append("*Not available in this EOS, so not used: " + clean(", ".join(v["options_off"]), 200) + ".*")
    if v["receipt_id"]: r.append("Signed receipt: `" + re.sub(r"[^A-Za-z0-9._:-]", "", v["receipt_id"]) + "`")
    return "\n\n".join(r)


def look_online(eos, question, answer):
    s = int(min(30, eos.left() - 6))
    if s < 5: return {"error": "no time left"}
    d, code, msg, _ = eos.call("POST", "/v2/online/check", {"question": question[:4000], "answer": answer[:40000], "max_seconds": s}, limit=s + 5)
    if d is None or d.get("object") != "online.check": return {"error": "this EOS has it switched off" if code in ("store_disabled", "http_404", "not_found", "online_off") else msg or "unreadable reply"}
    L = lambda k: [x for x in d.get(k) or [] if isinstance(x, dict)]; url = lambda u: u if isinstance(u, str) and re.match(r"https?://[^\s<>]+$", u) else ""
    items = [{"text": str(x.get("text") or ""), "outcome": str(x.get("outcome") or ""), "sites": [{"site": str(m.get("title") or m.get("archive") or "page"), "url": url(m.get("url"))} for m in [x.get("match")] if isinstance(m, dict) and url(m.get("url"))]} for x in L("references")]
    for x in L("statements"):
        P = [p for p in x.get("sources") or [] if isinstance(p, dict) and url(p.get("url"))]; P = [p for p in P if p.get("supports") is True] or P
        items.append({"text": str(x.get("text") or ""), "outcome": str(x.get("outcome") or ""), "sites": [{"site": str(p.get("site") or "page"), "url": url(p["url"])} for p in P[:3]]})
    return {"items": items, "sent": [str(x.get("text") or "") for x in L("sent_online")], "silent": [str(x) for x in d.get("search_silent") or []][:5]}


def to_rewrite(v):
    """EOS stopped something that your model can write again."""
    return v["verified"] and (v["action"] == "REGENERATE" or any(s["status"] == "blocked" or s["note"] for s in v["sentences"] if s["status"] != "verified"))


def unthink(x):
    """The answer without the reasoning that some models write before it."""
    return re.sub(r"(?s)<think>.*?</think>", "", text_of(x)).strip()


class GeodesiaEOSAnswerCheck(Component):
    display_name = "EOS Verify the answer"
    description = "Checks an AI answer sentence by sentence against your documents. With a language model connected, it rewrites once what does not hold and checks again."
    icon = "ShieldCheck"
    name = "GeodesiaEOSAnswerCheck"

    inputs = [
        MessageTextInput(name="question", display_name="Question", required=True, info='Or one JSON text with everything: {"question": "...", "answer": "...", "documents": [{"title": "...", "text": "..."}]}. This is how a watsonx Orchestrate agent calls it.'),
        HandleInput(name="documents", display_name="Documents", input_types=DOC_TYPES, is_list=True, required=False, info="The same passages the answer was written from."),
        MessageTextInput(name="answer", display_name="Answer to verify", required=False, info="The draft of your language model."),
        HandleInput(name="model", display_name="Language Model (rewrite)", input_types=["LanguageModel"], required=False, info="Optional. Rewrites the answer once when EOS stops a sentence."),
        BoolInput(name="eos_on", display_name="EOS – Epistemic Operating System", value=True, info="On = EOS checks. Off = EOS is not called and nothing is checked."),
        BoolInput(name="think_deeper", display_name="Think deeper", value=False, info="The same model also reads again the article or section that a sentence names. Slower and stricter - it can also stop true sentences."),
        BoolInput(name="online_check", display_name="Online check", value=False, info="A second look on the web, after the check on your documents. It looks up the references in public archives and the sentences on web pages, read by the same model. The sentences and references are sent online; your documents are not."),
        BoolInput(name="show_report", display_name="Show the report", value=True),
        MessageTextInput(name="as_of", display_name="Evaluate as of (YYYY-MM-DD)", advanced=True, info="Only versions in force on this day count. Empty = today."),
        *CONNECTION,
    ]
    outputs = [
        Output(name="checked_answer", display_name="Checked Answer", method="checked_answer"),
        Output(name="evaluation", display_name="Evaluation", method="evaluation"),
    ]

    def _pre_run_setup(self): self._view = None

    def _check(self):
        if getattr(self, "_view", None): return self._view
        q, a, D = text_of(self.question).strip(), unthink(self.answer), self.documents
        if not a and q[:1] == "{":                                               # everything in one text
            try: j = json.loads(q)
            except ValueError: j = None
            if isinstance(j, dict) and isinstance(j.get("answer"), str): q, a, D = text_of(j.get("question")).strip(), unthink(j["answer"]), D or j.get("documents")
        if not self.eos_on: v = {**view_of(None, "eos_off", "", [], a), "action": "OFF", "error": ""}
        elif not a: v = view_of(None, "answer_required", "There is no answer to check: connect Answer and Documents, or send one JSON text with question, answer and documents.", [], a)
        elif text_of(self.as_of).strip() and not day_of(text_of(self.as_of)): v = view_of(None, "invalid_date", BAD_DATE, [], a)
        else:
            try: docs = documents_of(D)
            except ValueError as e: docs = None; v = view_of(None, "invalid_input", str(e), [], a)
            if docs is not None: v = self._judge(q, docs, a)
        self._view = v; self.status = ACTIONS[v["action"]]; return v

    def _judge(self, q, docs, a):
        eos = Eos(self.eos_url, self.eos_api_key, self.timeout); app, deeper = app_name(text_of(self.application)), bool(self.think_deeper)
        v = view_of(*eos.evaluate(request_for(q, docs, a, app, text_of(self.as_of), deeper)), a, docs); bad = [s for s in v["sentences"] if s["status"] != "verified"]
        if self.model and to_rewrite(v) and eos.left() > 25:
            b = self._rewrite(q, docs, a, bad)
            if b:
                w = view_of(*eos.evaluate(request_for(q, docs, b, app, text_of(self.as_of), deeper, 1)), b, docs)
                if w["verified"]: w["rewritten"] = [s["text"] for s in bad]; v = w
        if self.online_check: v["online"] = look_online(eos, q, v["answer"])
        return v

    def _rewrite(self, q, docs, a, bad):
        S = "\n\n".join(f"[{i}] {d.get('title', '')}\n{d['text']}" for i, d in enumerate(docs, 1))
        F = "\n".join(f"- {s['text']}" + (f" ({s['note']})" if s["note"] else f" (the source says: {s['source'][:400]})" if s["source"] else "") + (f" ({s['suggestion']})" if s["suggestion"] else "") for s in bad)
        p = f"Answer the question using only the sources. Reply in the language of the question, with the answer only.\n\n<sources>\n{S[:200000]}\n</sources>\n\nQuestion: {q}\n\nPrevious answer:\n{a}\n\nThese sentences of the previous answer do not hold. Correct them or leave them out:\n{F}"
        try: t = self.model.invoke(p); t = getattr(t, "content", t)
        except Exception: return ""                                              # noqa: BLE001 - the first answer keeps its judgement
        return unthink("".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in t) if isinstance(t, list) else str(t))

    def checked_answer(self) -> Message:
        v = self._check(); t = v["answer"] if v["action"] == "OFF" else delivery(v)
        return Message(text=t + ("\n\n---\n\n" + report(v) if self.show_report else ""))

    def evaluation(self) -> Data:
        v = self._check(); return Data(data={**v, "text": delivery(v) if v["action"] != "OFF" else v["answer"]})
