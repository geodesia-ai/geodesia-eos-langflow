class GeodesiaEOSDocuments(Component):
    display_name = "EOS Load documents"
    description = "Loads whole documents, in order, into the EOS knowledge graph. Use it in the same flow that fills your vector store: EOS then knows the headings above each passage."
    icon = "Network"
    name = "GeodesiaEOSDocuments"

    inputs = [HandleInput(name="documents", display_name="Document Pieces", input_types=DOC_TYPES, is_list=True, required=True, info="All the pieces of each document, in reading order, with file name or title."), *CONNECTION]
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
        for i, d in D.items():
            if error: break
            for a in range(0, len(d["passages"]), 200):
                piece = {"id": i, "title": d["title"], "passages": d["passages"][a:a + 200], "append": a > 0, **({"complete": False} if whole and a + 200 < len(d["passages"]) else {})}      # the old text stays until the last piece is in
                r, code, msg, _ = eos.call("PUT", "/v2/knowledge/documents", {"application": app, "documents": [piece]})
                if code == "unknown_field" and piece.pop("complete", None) is False: whole = False; r, _, msg, _ = eos.call("PUT", "/v2/knowledge/documents", {"application": app, "documents": [piece]})
                if r is None: error = msg; break
            if error: break
            n += 1
        self.status = error or f"{n} documents"
        return Data(data={"text": f"{n} of {len(D)} documents in the graph «{app}»." + (f" Stopped: {error}" if error else ""), "documents": n, "found": len(D), "complete": bool(D) and not error, "error": error, "application": app})
