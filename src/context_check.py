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
