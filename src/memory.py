class GeodesiaEOSMemory(Component):
    display_name = "EOS Memory and receipts"
    description = "Conflicts between sources, proposals, history, signed receipts."
    icon = "History"
    name = "GeodesiaEOSMemory"

    inputs = [
        DropdownInput(name="what", display_name="What to read", options=["Conflicts", "Proposals", "History", "Reviews to do", "Signed receipt"], value="Conflicts"),
        MessageTextInput(name="evaluation_id", display_name="Evaluation ID", info="Only for the signed receipt."), *CONNECTION,
    ]
    outputs = [Output(name="result", display_name="Result", method="read")]

    def read(self) -> Data:
        eos, app, w = Eos(self.eos_url, self.eos_api_key, self.timeout), app_name(text_of(self.application)), self.what
        if w == "Signed receipt":
            i = text_of(self.evaluation_id).strip()
            if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", i): return Data(data={"text": "The evaluation ID is required.", "error": "evaluation_required"})
            d, code, msg, _ = eos.call("GET", "/v2/evaluations/" + i, limit=30); x = d.get("receipt") if d else None
            k = eos.call("POST", "/v2/assurance/verify", x, limit=30)[0] if isinstance(x, dict) else None; k = k or {}
            r = {"text": f"Receipt {x.get('receipt_id')}: intact {'yes' if k.get('hash_valid') is True else 'no'}, valid signature {'yes' if k.get('signature_valid') is True else 'no'}. It proves that the record has not changed, not that it is true." if isinstance(x, dict) else "No receipt: " + (msg or "not stored"),
                 "intact": k.get("hash_valid") is True, "valid_signature": k.get("signature_valid") is True, "receipt": x, "error": code}
        else:
            d, code, msg, _ = eos.call("GET", "/v2/knowledge/" + {"Conflicts": "conflicts", "Proposals": "proposals", "History": "commits", "Reviews to do": "debt"}.get(w, "conflicts"), params={"application": app}, limit=30)
            L = [x for x in ((d or {}).get("reviews" if w == "Reviews to do" else "data") or []) if isinstance(x, dict)]
            line = lambda x: " · ".join(str(x[k]) for k in ("relation", "operation", "kind", "reason", "status", "created_at") if x.get(k)) + "".join(f"\n  {n.upper()}: “{str(x[n].get('quote') or '')[:200]}”" for n in ("a", "b") if isinstance(x.get(n), dict))
            r = {"text": "\n".join("- " + line(x) for x in L[:20]) or ("Not available: " + msg if d is None else "Nothing to show."), "count": len(L), "items": L[:50], "error": code}
        self.status = r["text"][:200]; return Data(data=r)
