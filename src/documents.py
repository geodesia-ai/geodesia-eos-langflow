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
