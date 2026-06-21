class ToolRegistry:
    def __init__(self):
        self._registry = {
            "kenyalaw_search": {
                "description": "Primary authority search for Kenyan statutes, judgments, and legal precedents.",
                "capabilities": ["primary_law", "kenyan_jurisprudence", "official_citations"],
                "use_case": "Always use for Kenya-specific legal grounding."
            },
            "brave_search": {
                "description": "General web search for context, international precedents, and secondary materials.",
                "capabilities": ["general_web", "commonwealth_law", "secondary_commentary"],
                "use_case": "Use when primary Kenyan sources are unavailable or broad context is needed."
            }
        }

    def get_tools(self):
        return self._registry

    def find_by_capability(self, capability: str):
        return [k for k, v in self._registry.items() if capability in v.get("capabilities", [])]
from pydantic import BaseModel, Field
from typing import List, Dict


class ToolSpec(BaseModel):
    name: str
    purpose: str
    when_to_use: List[str] = Field(default_factory=list)
    failure_modes: List[str] = Field(default_factory=list)
    recovery_tools: List[str] = Field(default_factory=list)


class ToolRegistry:
    def __init__(self):
        self._registry: Dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec):
        self._registry[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._registry.get(name)

    def list_tools(self) -> List[ToolSpec]:
        return list(self._registry.values())


def default_registry() -> ToolRegistry:
    reg = ToolRegistry()
    reg.register(ToolSpec(
        name="brave_search",
        purpose="Broad web discovery focused on Brave search",
        when_to_use=["initial_search", "followup_targeted_search"],
        failure_modes=["no_results", "network_error"],
        recovery_tools=["exact_title_search", "site_search"],
    ))
    reg.register(ToolSpec(
        name="browser_fetch_firefox",
        purpose="Headless browser fetch for dynamic pages and JS rendering",
        when_to_use=["open_source", "inspect_quality"],
        failure_modes=["page_timeout", "webdriver_error"],
        recovery_tools=["http_fetch", "pdf_text_extract", "parent_url_fetch"],
    ))
    reg.register(ToolSpec(
        name="http_fetch",
        purpose="Simple HTTP GET for static pages",
        when_to_use=["fallback_open"],
        failure_modes=["404", "timeout"],
        recovery_tools=["browser_fetch_firefox", "pdf_text_extract"],
    ))
    reg.register(ToolSpec(
        name="pdf_text_extract",
        purpose="Extract text from PDFs",
        when_to_use=["pdf_url"],
        failure_modes=["garbled_text", "ocr_needed"],
        recovery_tools=["parent_url_fetch", "exact_title_search"],
    ))
    return reg
