class GeodesiaEOSStatus(Component):
    display_name = "EOS status"
    description = "Is EOS ready, and what is switched on?"
    icon = "Activity"
    name = "GeodesiaEOSStatus"

    inputs = [*CONNECTION]
    outputs = [Output(name="result", display_name="Result", method="read")]

    def read(self) -> Data:
        eos = Eos(self.eos_url, self.eos_api_key, self.timeout)
        p, code, msg, _ = eos.call("GET", "/ready", limit=10); c, _, _, _ = eos.call("GET", "/v2/capabilities", limit=20) if p else (None, "", "", ""); c = c or {}
        M = c.get("modules") if isinstance(c.get("modules"), dict) else {}; on = sorted(k for k, m in M.items() if isinstance(m, dict) and m.get("present") and m.get("default") != "off")
        r = {"text": "EOS is ready. Modules: " + ", ".join(on) if p else "EOS is not available: " + msg, "ready": p is not None, "modules": on, "error": code}
        self.status = r["text"][:200]; return Data(data=r)
