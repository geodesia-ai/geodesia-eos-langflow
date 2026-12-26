class GeodesiaEOSPromptFix(Component):
    display_name = "EOS Correct the prompt"
    description = "Corrects your prompt from the sentences EOS stopped in an answer. The result has the documents already in place, ready for the model."
    icon = "PencilLine"
    name = "GeodesiaEOSPromptFix"

    inputs = [
        MultilineInput(name="prompt_template", display_name="Prompt", required=True, info="Your prompt, with [[CONTEXT]] exactly once where the documents go."),
        HandleInput(name="documents", display_name="Documents", input_types=DOC_TYPES, is_list=True, required=True),
        MessageTextInput(name="answer", display_name="Answer already written", required=True), *CONNECTION,
    ]
    # EOS returns the prompt with the documents already in place
    outputs = [Output(name="corrected_prompt", display_name="Corrected Prompt", method="correct"), Output(name="details", display_name="Details", method="details")]

    def _pre_run_setup(self): self._r = None

    def _run_fix(self):
        if getattr(self, "_r", None): return self._r
        m, d, code, msg = re.sub(r"\{\{\s*CONTEXT\s*\}\}|\[\[\s*CONTEXT\s*\]\]", "{{CONTEXT}}", text_of(self.prompt_template)), None, "", ""
        try: docs = documents_of(self.documents)
        except ValueError as e: docs, code, msg = [], "invalid_input", str(e)
        if m.count("{{CONTEXT}}") != 1: code, msg = "invalid_template", "The prompt must contain [[CONTEXT]] exactly once."
        elif not docs: code, msg = code or "no_documents", msg or "No documents."
        else: d, code, msg, _ = Eos(self.eos_url, self.eos_api_key, self.timeout).call("POST", "/v1/correggi-prompt", {"prompt_template": m, "context": [{k: x[k] for k in ("text", "title", "label") if k in x} for x in docs], "answer": text_of(self.answer)})
        if d is not None and not isinstance(d.get("corrected_prompt"), str): d, code, msg = None, "eos_malformed", "EOS sent no corrected prompt"
        p = d["corrected_prompt"] if d else m
        self._r = {"text": p.replace("{{CONTEXT}}", "[[CONTEXT]]"), "modified": bool(d and d.get("modified") is True), "verified": d is not None, "error": code, "message": msg}; self.status = msg or ("corrected" if self._r["modified"] else "no change needed"); return self._r

    def correct(self) -> Message: return Message(text=self._run_fix()["text"])

    def details(self) -> Data: return Data(data=dict(self._run_fix()))
