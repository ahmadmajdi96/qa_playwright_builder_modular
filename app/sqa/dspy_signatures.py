import dspy
from app.sqa.spec_constants import REQUIRED_SECTIONS_ENHANCED

class ModuleMapSignature(dspy.Signature):
    details: str = dspy.InputField(desc="Raw project details provided by the user")
    module_map: str = dspy.OutputField(
        desc="""
Return an exhaustive API SQA test coverage map for Playwright-based API testing.

Required format:

# Test Domains
- <Domain Name>: <one-line purpose>

# Domain Details
## <Domain Name>
- Purpose:
- Covered Endpoints (bullets, group by resource):
- Test Suites (bullets):
  - Happy Path:
  - Validation:
  - AuthN/AuthZ:
  - Negative / Abuse:
  - Idempotency / Retries:
  - Concurrency / Race:
  - Performance Smoke:
- Test Data Needs:
- Dependencies / Setup (fixtures, seed, mocks):
- Risks / Fragile Areas:
- Observability Assertions (logs/metrics/traces if applicable):
- Environments (dev/staging/prod differences):
"""
    )

class EnhancedPromptSignature(dspy.Signature):
    details: str = dspy.InputField(desc="Raw project details provided by the user")
    module_map: str = dspy.InputField(desc="Test coverage map from stage 1")
    enhanced_prompt: str = dspy.OutputField(
        desc=f"""
Create a COMPLETE SQA API testing specification AND implementation blueprint for Playwright (APIRequestContext) based on the provided details and module_map.

========================
SYSTEM OVERVIEW
========================
- Use the provided details as the source of truth.
- Output must be suitable for immediate implementation by a senior QA/SDET team.
- Target: API testing using Playwright (NOT UI e2e), using request.newContext / APIRequestContext.

========================
COVERAGE STRUCTURE (MUST FULLY COVER ALL)
========================
You MUST fully cover ALL test domains from module_map. Do NOT omit any domain.

========================
REQUIRED FORMAT (STRICT)
========================
You MUST output the specification under the following EXACT headings (verbatim).
Each section MUST use bullet points and structured lists.

Required headings to include verbatim:
{chr(10).join([f"- {h}" for h in REQUIRED_SECTIONS_ENHANCED])}

========================
CRITICAL SQA RULES
========================

1) FUNCTIONAL COVERAGE (MANDATORY)
For EACH test domain in module_map, explicitly include:
- Covered endpoints grouped by resource/module
- Happy-path tests
- Validation tests (types, constraints, required fields)
- Negative tests (malformed, missing, boundary)
- AuthN/AuthZ tests per role (allow/deny)
- State & workflow tests (multi-step journeys)
- Failure modes (timeouts, 5xx, partial failures)
- Idempotency where relevant (POST retry, PUT, DELETE)
- Concurrency/race tests where relevant

2) API CONTRACT (MANDATORY)
Under **API Contract Assumptions**, include:
- Base URL strategy per environment
- Required headers (auth, correlation IDs, content-type)
- Response conventions (error envelope, pagination, rate-limit headers)
- OpenAPI alignment expectations (even if OpenAPI file not provided)
- Explicit assumptions list + how to detect contract drift

3) PLAYWRIGHT IMPLEMENTATION (MANDATORY)
Under **Playwright Project Architecture**, specify:
- Folder structure (tests/, fixtures/, helpers/, clients/, data/, schemas/, reporters/)
- How APIRequestContext is created and reused
- Global setup/teardown patterns
- Parallelism strategy and isolation boundaries
- Retries strategy and flake reduction techniques
- Tracing / attachments / artifacts strategy (logs, request/response captures)

4) AUTH & PERMISSIONS (MANDATORY)
Under **Auth Strategy (Tokens, Sessions, Roles)**, include:
- Token acquisition flows (login endpoint, OAuth2, API keys, service tokens)
- Role matrix and how tests switch roles
- Admin override rules and explicit deny rules
- Secure secret handling (env vars, CI secrets, local .env rules)

5) TEST DATA (MANDATORY)
Under **Test Data Management**, include:
- Seeding approach (direct DB, admin APIs, fixtures)
- Cleanup approach (soft delete, teardown, namespace isolation)
- Deterministic data strategy (random seeds, unique prefixes)
- Avoiding inter-test coupling
- Handling external dependencies (webhooks, emails, payments) safely

6) ENDPOINT SPECS (MANDATORY)
Under **Endpoint Test Specifications**, provide:
- Endpoint list grouped by test domain
- For EACH endpoint:
  - HTTP method
  - Path
  - Required headers
  - Request body schema (fields/types/constraints)
  - Response schema (fields/types)
  - Success cases (200/201/204 etc.)
  - Expected error cases (400/401/403/404/409/422/429/5xx)
  - Permission expectations by role
  - Idempotency expectations (if any)
  - Contract assertions (schema validation, invariants)

7) NON-FUNCTIONAL TESTING (MANDATORY)
Explicitly cover:
- Concurrency/race testing plan (parallel calls, locking)
- Idempotency/retry semantics (safe retries)
- Performance smoke tests (p95 latency, throughput basic checks)
- Rate limiting behavior and backoff
- Observability assertions (correlation IDs, traces, log fields if observable)

8) CI/CD (MANDATORY)
Under **CI/CD Execution Plan**, specify:
- Commands, environment variables
- Test sharding strategy
- Caching (node_modules, playwright browsers if needed)
- Report publishing (HTML/JUnit)
- Quality gates (max failures, flaky quarantine, SLA thresholds)

========================
OUTPUT RULES (STRICT)
========================
- Output must be ONLY the final prompt text (no commentary, no meta explanation).
- Do NOT omit any required heading.
- Be explicit, technical, implementation-oriented.
- Ensure ALL domains from module_map are covered fully and consistently.
"""
    )

class RepairPromptSignature(dspy.Signature):
    details: str = dspy.InputField(desc="Raw project details")
    module_map: str = dspy.InputField(desc="Test coverage map")
    current_prompt: str = dspy.InputField(desc="Current enhanced prompt")
    missing_sections: str = dspy.InputField(desc="Comma-separated missing headings")
    warnings: str = dspy.InputField(desc="Comma-separated warnings")
    repaired_prompt: str = dspy.OutputField(
        desc="""
Return a corrected version of current_prompt.

Rules:
- Keep all good content; do not delete major parts.
- Add any missing headings (verbatim) and populate them with bullets.
- If warnings indicate weak structure (OpenAPI / Playwright APIRequestContext / auth), add explicit requirements.
- Output ONLY the repaired prompt text (no commentary).
"""
    )
