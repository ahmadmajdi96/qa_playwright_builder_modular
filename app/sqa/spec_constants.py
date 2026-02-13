from typing import Dict, List

REQUIRED_SECTIONS_ENHANCED: List[str] = [
    "System Under Test Summary",
    "Testing Goals & Scope",
    "Test Domains & Coverage",
    "API Contract Assumptions",
    "Environment & Configuration",
    "Auth Strategy (Tokens, Sessions, Roles)",
    "Test Data Management",
    "Playwright Project Architecture",
    "Test Suite Design",
    "Endpoint Test Specifications",
    "Negative & Edge Case Catalog",
    "Concurrency, Idempotency, Retries",
    "Performance Smoke & SLAs",
    "Mocking & External Integrations Strategy",
    "Observability & Debugging",
    "CI/CD Execution Plan",
    "Reporting & Quality Gates",
    "Security Testing (API-level)",
    "Acceptance Criteria",
    "Deliverables Checklist",
]

REQUIRED_TEST_PLAN_MARKERS: List[str] = [
    "System Under Test Summary",
    "Testing Goals",
    "Test Domains",
    "Endpoint Test Specifications",
    "Negative",
    "Concurrency",
    "Performance",
    "CI/CD",
    "Reporting",
    "Acceptance Criteria",
    "Deliverables",
]

REQUIRED_PLAYWRIGHT_CODE_MARKERS: List[str] = [
    "package.json",
    "playwright.config",
    "tests",
    "APIRequestContext",
    "test(",
    "expect(",
    "globalSetup",
    "dotenv",
]

REQUIRED_ENDPOINTS_BLUEPRINT_MARKERS: List[str] = [
    "OpenAPI",
    "Base URL",
    "Authentication",
    "Global Headers",
    "Endpoints",
    "Request",
    "Response",
    "Error",
]

MARKER_ALIASES_TEST_PLAN: Dict[str, List[str]] = {
    "Testing Goals": ["testing goals", "goals", "quality goals"],
    "CI/CD": ["ci/cd", "pipeline", "github actions", "gitlab ci"],
    "Deliverables": ["deliverables", "artifacts", "outputs"],
}

MARKER_ALIASES_PLAYWRIGHT_CODE: Dict[str, List[str]] = {
    "playwright.config": ["playwright.config", "playwright.config.ts", "playwright.config.js"],
    "package.json": ["package.json"],
    "APIRequestContext": ["apirequestcontext", "request.newcontext", "api request context"],
    "globalSetup": ["globalsetup", "global setup"],
    "dotenv": ["dotenv", ".env"],
}

MARKER_ALIASES_ENDPOINTS_BLUEPRINT: Dict[str, List[str]] = {
    "Base URL": ["base url", "baseurl"],
    "Global Headers": ["global headers", "common headers", "default headers"],
    "Endpoints": ["endpoints", "endpoint list", "paths"],
    "Request": ["request", "request body", "payload"],
    "Response": ["response", "response schema"],
    "Error": ["error", "errors", "error responses"],
}
