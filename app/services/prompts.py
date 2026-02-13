from typing import Dict, List

def build_testing_plan_prompt(enhanced_prompt: str) -> List[Dict[str, str]]:
    system = (
        "You are a principal QA architect and senior SDET. "
        "You must produce a complete, coherent, implementation-ready ENHANCED API TESTING PLAN."
    )
    user = (
        "Use the following enhanced SQA prompt to produce the FINAL ENHANCED TESTING PLAN. "
        "Follow it strictly and include all requested deliverables. "
        "Output a single document with concrete, actionable content.\n\n"
        f"{enhanced_prompt}\n\n"
        "ADDITIONAL OUTPUT RULES:\n"
        "- Use Markdown headings (##) matching the enhanced prompt headings.\n"
        "- Include an explicit per-domain coverage table (Domain -> Endpoints -> Suites).\n"
        "- Ensure Endpoint Test Specifications includes payloads/headers/body parameters to be tested (schemas + examples).\n"
        "- Output ONLY the final plan document.\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]

def build_testing_plan_repair(enhanced_prompt: str, current_output: str, missing: List[str], warnings: List[str]) -> List[Dict[str, str]]:
    system = "You are a principal QA architect. Repair and complete an enhanced API testing plan to satisfy missing deliverables."
    user = (
        "You previously generated an enhanced API testing plan but it failed validation.\n\n"
        "ENHANCED PROMPT (source of truth):\n"
        f"{enhanced_prompt}\n\n"
        "CURRENT OUTPUT:\n"
        f"{current_output}\n\n"
        "MISSING REQUIRED DELIVERABLES:\n"
        f"{', '.join(missing)}\n\n"
        "WARNINGS:\n"
        f"{', '.join(warnings)}\n\n"
        "INSTRUCTIONS:\n"
        "- Return a corrected and completed full enhanced testing plan document.\n"
        "- Do NOT remove good content; extend it.\n"
        "- Ensure endpoints include headers/payload/body parameters to be tested.\n"
        "- Ensure CI/CD, reporting, quality gates, auth strategy, and Playwright APIRequestContext usage are explicit.\n"
        "- Output ONLY the final corrected document.\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]

def build_playwright_project_prompt(enhanced_prompt: str, testing_plan: str) -> List[Dict[str, str]]:
    system = (
        "You are a senior SDET and Playwright expert. "
        "You must produce a FULL Playwright (TypeScript) API testing project as a single text output. "
        "This output must be executable when copied into files.\n\n"
        "CRITICAL: Target API testing only using APIRequestContext.\n"
        "CRITICAL: Include file headers like:\n"
        "### FILE: package.json\n"
        "### FILE: playwright.config.ts\n"
        "### FILE: tests/<name>.spec.ts\n"
        "### FILE: fixtures/<name>.ts\n"
        "### FILE: helpers/<name>.ts\n"
        "### FILE: global-setup.ts\n"
        "### FILE: README.md\n"
        "### FILE: .env.example\n"
    )
    user = (
        "SOURCE OF TRUTH #1 (Enhanced SQA Spec):\n"
        f"{enhanced_prompt}\n\n"
        "SOURCE OF TRUTH #2 (Enhanced Testing Plan):\n"
        f"{testing_plan}\n\n"
        "TASK:\n"
        "Create the FULL Playwright API testing project code.\n\n"
        "STRICT REQUIREMENTS:\n"
        "1) Must use Playwright test runner and APIRequestContext (request.newContext).\n"
        "2) Must implement:\n"
        "- Configurable baseURL and env handling (.env + CI)\n"
        "- Auth token acquisition + role switching helpers\n"
        "- Shared request client wrapper that logs request/response on failure (safe redaction)\n"
        "- Schema/assertion helpers (basic runtime validation + invariants)\n"
        "- Deterministic test data seeding + cleanup strategy (prefix per worker)\n"
        "- A `helpers/data-generators.ts` module with dummy data builders for each domain\n"
        "- Parallel-safe isolation\n"
        "- Retries strategy (only where safe) + idempotency tests when applicable\n"
        "- Reporters (html + junit) and artifacts\n"
        "3) Tests:\n"
        "- Provide representative tests covering each domain and key endpoints.\n"
        "- Include negative/validation/authz cases.\n"
        "- Include at least one concurrency/race test pattern and one performance smoke test pattern.\n"
        "- All tests MUST use dummy data from `helpers/data-generators.ts` when creating requests.\n"
        "- EVERY test file MUST import `test` and `expect` from `fixtures/api-context` (not from @playwright/test).\n"
        "- EVERY test file MUST use the `apiRequestContext` fixture in at least one hook or test (e.g., `test.beforeEach(async ({ apiRequestContext }) => { ... })`).\n"
        "- EVERY test file MUST contain at least one `expect(...)` assertion.\n"
        "4) Output must be ONLY the complete multi-file code text using the '### FILE:' delimiters.\n"
        "5) Do NOT wrap any file contents in code fences (no ``` or ''' in any file).\n"
        "6) playwright.config.ts must be valid TypeScript. Ensure reporter is a valid array of entries and include ['list'] as one entry.\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]

def build_playwright_project_repair(enhanced_prompt: str, testing_plan: str, current_output: str, missing: List[str], warnings: List[str]) -> List[Dict[str, str]]:
    system = (
        "You are a senior SDET and Playwright expert. Repair the multi-file Playwright API test project output so it "
        "satisfies missing deliverables and stays consistent with the enhanced spec and plan."
    )
    user = (
        "ENHANCED SPEC:\n"
        f"{enhanced_prompt}\n\n"
        "ENHANCED TEST PLAN:\n"
        f"{testing_plan}\n\n"
        "CURRENT PLAYWRIGHT PROJECT OUTPUT:\n"
        f"{current_output}\n\n"
        "MISSING DELIVERABLES:\n"
        f"{', '.join(missing)}\n\n"
        "WARNINGS:\n"
        f"{', '.join(warnings)}\n\n"
        "INSTRUCTIONS:\n"
        "- Return a corrected, completed FULL Playwright API testing project.\n"
        "- Preserve the '### FILE:' structure.\n"
        "- Ensure APIRequestContext usage, tests, config, env, auth, and reporters exist.\n"
        "- Ensure `helpers/data-generators.ts` exists and tests use its dummy data builders.\n"
        "- If warnings include `test_missing_api_request_context`, update those test files to destructure `apiRequestContext` from fixtures in at least one hook/test.\n"
        "- If warnings include `test_missing_expect`, add at least one `expect(...)` assertion in those files.\n"
        "- Ensure all test files import `test` and `expect` from `fixtures/api-context`.\n"
        "- Do NOT wrap any file contents in code fences.\n"
        "- Ensure playwright.config.ts is valid TypeScript with a correct reporter array.\n"
        "- Output ONLY the final corrected multi-file code text.\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]

def build_endpoints_blueprint_prompt(enhanced_prompt: str, testing_plan: str, playwright_project: str) -> List[Dict[str, str]]:
    system = (
        "You are a principal QA architect and API contract analyst. "
        "Produce a MASTER Endpoints Blueprint that lists ALL endpoints to be tested with full request details.\n\n"
        "CRITICAL: Include base URL, auth, global headers, and a COMPLETE endpoint list grouped by domain.\n"
        "CRITICAL: For each endpoint include method, path, headers, query params, path params, body schema, example payloads, "
        "response schema, and expected error cases.\n"
        "CRITICAL: Output must be OpenAPI-ready in structure (even if not full YAML).\n"
    )
    user = (
        "SOURCE OF TRUTH #1 (Enhanced SQA Spec):\n"
        f"{enhanced_prompt}\n\n"
        "SOURCE OF TRUTH #2 (Enhanced Testing Plan):\n"
        f"{testing_plan}\n\n"
        "SOURCE OF TRUTH #3 (Playwright Project Code):\n"
        f"{playwright_project}\n\n"
        "TASK:\n"
        "Produce the MASTER Endpoints Blueprint.\n\n"
        "STRICT REQUIREMENTS:\n"
        "1) Group endpoints by domain.\n"
        "2) For each endpoint include:\n"
        "- HTTP method\n"
        "- Path\n"
        "- Purpose\n"
        "- Required headers (global + endpoint-specific)\n"
        "- Auth requirements (which roles)\n"
        "- Query params (name, type, required, constraints)\n"
        "- Path params (name, type, constraints)\n"
        "- Request body (schema + field constraints + example JSON)\n"
        "- Response body (schema + example JSON)\n"
        "- Expected error responses (400/401/403/404/409/422/429/5xx)\n"
        "- Idempotency and retry semantics (if relevant)\n"
        "3) Include a short 'How tests map to endpoints' section referencing the Playwright suite structure.\n"
        "4) Output ONLY the final blueprint document (no commentary).\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]

def build_endpoints_blueprint_repair(enhanced_prompt: str, testing_plan: str, playwright_project: str, current_output: str, missing: List[str], warnings: List[str]) -> List[Dict[str, str]]:
    system = "You are a principal QA architect. Repair the endpoints blueprint so it is complete and consistent."
    user = (
        "ENHANCED SPEC:\n"
        f"{enhanced_prompt}\n\n"
        "ENHANCED TEST PLAN:\n"
        f"{testing_plan}\n\n"
        "PLAYWRIGHT PROJECT OUTPUT:\n"
        f"{playwright_project}\n\n"
        "CURRENT ENDPOINTS BLUEPRINT:\n"
        f"{current_output}\n\n"
        "MISSING DELIVERABLES:\n"
        f"{', '.join(missing)}\n\n"
        "WARNINGS:\n"
        f"{', '.join(warnings)}\n\n"
        "INSTRUCTIONS:\n"
        "- Return a corrected, completed FULL endpoints blueprint.\n"
        "- Ensure every endpoint includes headers, query/path/body parameters, examples, and error cases.\n"
        "- Keep OpenAPI-ready structure.\n"
        "- Output ONLY the final corrected document.\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_playwright_fix_prompt(
    error_file: str,
    error_line: int | None,
    error_col: int | None,
    log_tail: str,
    file_content: str,
) -> List[Dict[str, str]]:
    system = (
        "You are a senior TypeScript engineer. Fix syntax/runtime issues in Playwright config or test files "
        "with minimal changes."
    )
    user = (
        "You will be given a failing file, its error location, and a log tail. "
        "Return the FULL corrected file content with minimal changes.\n\n"
        "REQUIREMENTS:\n"
        "- Keep changes minimal and focused on the error.\n"
        "- Preserve existing formatting where possible.\n"
        "- Output ONLY the corrected file content. No code fences, no commentary.\n\n"
        f"ERROR FILE: {error_file}\n"
        f"ERROR LINE: {error_line}\n"
        f"ERROR COLUMN: {error_col}\n\n"
        "LOG TAIL:\n"
        f"{log_tail}\n\n"
        "CURRENT FILE CONTENT:\n"
        f"{file_content}\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
