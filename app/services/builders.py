from typing import Any, Dict, Tuple
from app.services.novita_client import novita_chat
from app.services.prompts import (
    build_testing_plan_prompt,
    build_testing_plan_repair,
    build_playwright_project_prompt,
    build_playwright_project_repair,
    build_endpoints_blueprint_prompt,
    build_endpoints_blueprint_repair,
)
from app.utils.validation import validate_with_aliases
from app.utils.playwright_validation import validate_playwright_bundle_text
from app.sqa.spec_constants import (
    REQUIRED_TEST_PLAN_MARKERS,
    REQUIRED_PLAYWRIGHT_CODE_MARKERS,
    REQUIRED_ENDPOINTS_BLUEPRINT_MARKERS,
    MARKER_ALIASES_TEST_PLAN,
    MARKER_ALIASES_PLAYWRIGHT_CODE,
    MARKER_ALIASES_ENDPOINTS_BLUEPRINT,
)
from app.core.config import settings

def validate_test_plan_output(text: str) -> Dict[str, Any]:
    aliases = {m: [m.lower()] for m in REQUIRED_TEST_PLAN_MARKERS}
    aliases.update(MARKER_ALIASES_TEST_PLAN)
    v = validate_with_aliases(text, REQUIRED_TEST_PLAN_MARKERS, aliases, min_len=2200)
    lower = (text or "").lower()
    if "endpoint test specifications" not in lower and "endpoints" not in lower:
        v["warnings"].append("endpoints_not_found")
    if "ci/cd" not in lower and "pipeline" not in lower:
        v["warnings"].append("cicd_not_found")
    return v

def validate_playwright_code_output(text: str) -> Dict[str, Any]:
    aliases = {m: [m.lower()] for m in REQUIRED_PLAYWRIGHT_CODE_MARKERS}
    aliases.update(MARKER_ALIASES_PLAYWRIGHT_CODE)
    v = validate_with_aliases(text, REQUIRED_PLAYWRIGHT_CODE_MARKERS, aliases, min_len=1800)
    lower = (text or "").lower()
    if "apirequestcontext" not in lower and "request.newcontext" not in lower:
        v["warnings"].append("api_request_context_not_found")
    if "test(" not in lower or "expect(" not in lower:
        v["warnings"].append("tests_or_assertions_not_found")
    bundle_v = validate_playwright_bundle_text(text)
    if not bundle_v.ok:
        v["ok"] = False
    v.setdefault("errors", [])
    v["errors"].extend(bundle_v.errors)
    v["warnings"].extend(bundle_v.warnings)
    if bundle_v.errors:
        v["warnings"].extend(bundle_v.errors)
    return v

def validate_endpoints_blueprint_output(text: str) -> Dict[str, Any]:
    aliases = {m: [m.lower()] for m in REQUIRED_ENDPOINTS_BLUEPRINT_MARKERS}
    aliases.update(MARKER_ALIASES_ENDPOINTS_BLUEPRINT)
    v = validate_with_aliases(text, REQUIRED_ENDPOINTS_BLUEPRINT_MARKERS, aliases, min_len=2000)
    lower = (text or "").lower()
    if "headers" not in lower:
        v["warnings"].append("headers_not_found")
    if "request" not in lower and "payload" not in lower:
        v["warnings"].append("request_payload_not_found")
    if "response" not in lower:
        v["warnings"].append("response_schema_not_found")
    return v

async def build_testing_plan_with_validation(enhanced_prompt: str, max_repairs: int) -> Tuple[str, Dict[str, Any], int]:
    output = await novita_chat(build_testing_plan_prompt(enhanced_prompt), model=settings.builder_model, max_tokens=8192, temperature=0.2)
    v = validate_test_plan_output(output)
    repairs_done = 0
    while repairs_done < max_repairs and (not v["ok"] or v["warnings"]):
        output = await novita_chat(
            build_testing_plan_repair(enhanced_prompt, output, v["missing_markers"], v["warnings"]),
            model=settings.builder_model,
            max_tokens=8192,
            temperature=0.2,
        )
        repairs_done += 1
        v = validate_test_plan_output(output)
    return output, v, repairs_done

async def build_playwright_project_with_validation(enhanced_prompt: str, testing_plan: str, max_repairs: int) -> Tuple[str, Dict[str, Any], int]:
    output = await novita_chat(build_playwright_project_prompt(enhanced_prompt, testing_plan), model=settings.builder_model, max_tokens=8192, temperature=0.2)
    v = validate_playwright_code_output(output)
    repairs_done = 0
    while repairs_done < max_repairs and (not v["ok"] or v["warnings"]):
        output = await novita_chat(
            build_playwright_project_repair(enhanced_prompt, testing_plan, output, v["missing_markers"], v["warnings"]),
            model=settings.builder_model,
            max_tokens=8192,
            temperature=0.2,
        )
        repairs_done += 1
        v = validate_playwright_code_output(output)
    return output, v, repairs_done

async def build_endpoints_blueprint_with_validation(enhanced_prompt: str, testing_plan: str, playwright_project: str, max_repairs: int) -> Tuple[str, Dict[str, Any], int]:
    output = await novita_chat(
        build_endpoints_blueprint_prompt(enhanced_prompt, testing_plan, playwright_project),
        model=settings.builder_model,
        max_tokens=8192,
        temperature=0.2,
    )
    v = validate_endpoints_blueprint_output(output)
    repairs_done = 0
    while repairs_done < max_repairs and (not v["ok"] or v["warnings"]):
        output = await novita_chat(
            build_endpoints_blueprint_repair(enhanced_prompt, testing_plan, playwright_project, output, v["missing_markers"], v["warnings"]),
            model=settings.builder_model,
            max_tokens=8192,
            temperature=0.2,
        )
        repairs_done += 1
        v = validate_endpoints_blueprint_output(output)
    return output, v, repairs_done
