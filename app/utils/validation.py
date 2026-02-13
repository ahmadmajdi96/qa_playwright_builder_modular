import re
from typing import Any, Dict, List

def heading_present(text: str, heading: str) -> bool:
    pattern = re.compile(
        rf"""
        (^|\n)\s*#{{1,6}}\s*{re.escape(heading)}\b
        |(^|\n)\s*{re.escape(heading)}\s*[:\-]\s*
        |(^|\n)\s*[-*]\s*{re.escape(heading)}\b
        """,
        re.IGNORECASE | re.VERBOSE,
    )
    return bool(pattern.search(text))

def validate_enhanced_prompt(prompt: str, required_sections: List[str]) -> Dict[str, Any]:
    p = (prompt or "").strip()
    if not p:
        return {"ok": False, "missing_sections": required_sections[:], "warnings": ["empty_output"]}

    missing = [h for h in required_sections if not heading_present(p, h)]
    warnings: List[str] = []

    if len(p) < 1200:
        warnings.append("output_is_short_for_sqa_grade_prompt")
    if "openapi" not in p.lower():
        warnings.append("does_not_reference_openapi")
    if "apirequestcontext" not in p.lower() and "request.newcontext" not in p.lower():
        warnings.append("does_not_require_playwright_api_testing")
    if "authorization" not in p.lower() and "auth" not in p.lower():
        warnings.append("auth_strategy_is_weak_or_missing")

    return {"ok": len(missing) == 0, "missing_sections": missing, "warnings": warnings}

def validate_with_aliases(text: str, required: List[str], aliases_map: Dict[str, List[str]], min_len: int) -> Dict[str, Any]:
    t = (text or "").strip()
    if not t:
        return {"ok": False, "missing_markers": required[:], "warnings": ["empty_output"]}

    lower = t.lower()
    missing: List[str] = []
    for m in required:
        aliases = aliases_map.get(m, [m.lower()])
        if not any(a in lower for a in aliases):
            missing.append(m)

    warnings: List[str] = []
    if len(t) < min_len:
        warnings.append("output_is_short")

    return {"ok": len(missing) == 0, "missing_markers": missing, "warnings": warnings}
