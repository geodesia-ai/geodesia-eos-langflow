RELEASE = "0.1.3"


def newer_release(plugin, have=RELEASE):
    """The number of a newer release of the plugin, or "". Only "EOS status" asks: one request to the public page of the releases, with nothing about you in it. Offline it says nothing."""
    try: at = httpx.head(f"https://github.com/geodesia-ai/geodesia-eos-{plugin}/releases/latest", timeout=3, follow_redirects=False).headers.get("location", "")
    except Exception: return ""                                              # noqa: BLE001 - a notice never stops anything
    m, n = re.search(r"/releases/tag/v(\d+\.\d+\.\d+)$", at), lambda v: tuple(map(int, v.split(".")))
    return m[1] if m and n(m[1]) > n(have) else ""


def update_line(plugin, new): return f"\n\nVersion {new} of this plugin is available: https://github.com/geodesia-ai/geodesia-eos-{plugin}/releases/latest" if new else ""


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
        new = newer_release("langflow")
        r = {"text": ("EOS is ready. Modules: " + ", ".join(on) if p else "EOS is not available: " + msg) + update_line("langflow", new), "ready": p is not None, "modules": on, "error": code, "update": new}
        self.status = r["text"][:200]; return Data(data=r)
