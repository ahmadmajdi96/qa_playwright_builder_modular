import unittest
from app.utils.playwright_validation import validate_playwright_bundle_text
from app.utils.playwright_files import parse_file_bundle


def _bundle(files):
    parts = []
    for path, content in files.items():
        parts.append(f"### FILE: {path}\n{content}")
    return "\n\n".join(parts) + "\n"


class PlaywrightValidationTests(unittest.TestCase):
    def test_parse_file_bundle_package_json(self):
        text = _bundle(
            {
                "package.json": '{\n  "name": "pw",\n  "dependencies": {"@playwright/test": "^1.0.0",},\n}\n',
                "playwright.config.ts": "export default {};\n",
                "README.md": "ok\n",
                "global-setup.ts": "export default async () => {};\n",
                ".env.example": "PARCELFLOW_API_KEY=demo\n",
                "tests/sample.spec.ts": "import { test, expect } from '../fixtures/api-context';\n" "test('ok', async ({ apiRequestContext }) => { expect(1).toBe(1); });\n",
                "helpers/data-generators.ts": "export const Data = { ok: true };\n",
            }
        )
        files = parse_file_bundle(text)
        pkg = dict(files).get("package.json")
        self.assertIsNotNone(pkg)
        self.assertIn('"name": "pw"', pkg)

    def test_missing_data_generators_fails(self):
        text = _bundle(
            {
                "package.json": '{"name": "pw", "devDependencies": {"@playwright/test": "^1.0.0"}}',
                "playwright.config.ts": "export default {};\n",
                "README.md": "ok\n",
                "global-setup.ts": "export default async () => {};\n",
                ".env.example": "PARCELFLOW_API_KEY=demo\n",
                "tests/sample.spec.ts": "import { test, expect } from '../fixtures/api-context';\n" "test('ok', async ({ apiRequestContext }) => { expect(1).toBe(1); });\n",
            }
        )
        v = validate_playwright_bundle_text(text)
        self.assertFalse(v.ok)
        self.assertIn("missing_data_generators", v.errors)

    def test_missing_data_generators_usage_fails(self):
        text = _bundle(
            {
                "package.json": '{"name": "pw", "devDependencies": {"@playwright/test": "^1.0.0"}}',
                "playwright.config.ts": "export default {};\n",
                "README.md": "ok\n",
                "global-setup.ts": "export default async () => {};\n",
                ".env.example": "PARCELFLOW_API_KEY=demo\n",
                "helpers/data-generators.ts": "export const Data = { ok: true };\n",
                "tests/sample.spec.ts": "import { test, expect } from '../fixtures/api-context';\n" "test('ok', async ({ apiRequestContext }) => { expect(1).toBe(1); });\n",
            }
        )
        v = validate_playwright_bundle_text(text)
        self.assertFalse(v.ok)
        self.assertIn("tests_missing_data_generators", v.errors)

    def test_valid_bundle_passes(self):
        text = _bundle(
            {
                "package.json": '{"name": "pw", "devDependencies": {"@playwright/test": "^1.0.0"}}',
                "playwright.config.ts": "export default {};\n",
                "README.md": "ok\n",
                "global-setup.ts": "export default async () => {};\n",
                ".env.example": "PARCELFLOW_API_KEY=demo\n",
                "helpers/data-generators.ts": "export const DataGenerator = { ok: true };\n",
                "tests/sample.spec.ts": (
                    "import { test, expect } from '../fixtures/api-context';\n"
                    "import { DataGenerator } from '../helpers/data-generators';\n"
                    "test('ok', async ({ apiRequestContext }) => {\n"
                    "  expect(DataGenerator.ok).toBeTruthy();\n"
                    "});\n"
                ),
            }
        )
        v = validate_playwright_bundle_text(text)
        self.assertTrue(v.ok)


if __name__ == '__main__':
    unittest.main()
