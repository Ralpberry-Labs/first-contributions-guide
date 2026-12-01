import os
import sys
import unittest
import urllib.parse

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import find_good_first_issues as f  # noqa: E402

SAMPLE = {
    "items": [
        {
            "repository_url": "https://api.github.com/repos/octo/hello",
            "title": "  Fix typo in README ",
            "html_url": "https://github.com/octo/hello/issues/1",
            "comments": 2,
            "labels": [{"name": "good first issue"}, {"name": "docs"}],
            "updated_at": "2026-11-30T10:00:00Z",
        },
        {
            "repository_url": "https://api.github.com/repos/octo/hello",
            "title": "A pull request",
            "html_url": "https://github.com/octo/hello/pull/2",
            "pull_request": {},
        },
    ]
}


class TestQuery(unittest.TestCase):
    def test_defaults(self):
        q = f.build_query()
        self.assertIn('label:"good first issue"', q)
        self.assertIn("is:open", q)
        self.assertIn("no:assignee", q)
        self.assertNotIn("language:", q)

    def test_language_and_options(self):
        q = f.build_query("Python", "help wanted", no_assignee=False,
                          updated_since="2026-11-01", extra="stars:>500")
        self.assertIn("language:python", q)
        self.assertIn('label:"help wanted"', q)
        self.assertNotIn("no:assignee", q)
        self.assertIn("updated:>=2026-11-01", q)
        self.assertTrue(q.endswith("stars:>500"))

    def test_empty_label_rejected(self):
        with self.assertRaises(ValueError):
            f.build_query(label="  ")

    def test_url_caps_per_page(self):
        url = f.build_url("is:issue", limit=500)
        params = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(params["per_page"], ["100"])
        self.assertEqual(params["q"], ["is:issue"])

    def test_url_rejects_zero(self):
        with self.assertRaises(ValueError):
            f.build_url("x", limit=0)


class TestParsing(unittest.TestCase):
    def test_repo_from_url(self):
        self.assertEqual(f.repo_from_url("https://api.github.com/repos/a/b"), "a/b")
        self.assertEqual(f.repo_from_url("weird"), "weird")

    def test_parse_skips_prs(self):
        issues = f.parse_items(SAMPLE)
        self.assertEqual(len(issues), 1)
        self.assertEqual(issues[0]["repo"], "octo/hello")
        self.assertEqual(issues[0]["title"], "Fix typo in README")
        self.assertEqual(issues[0]["labels"], ["good first issue", "docs"])

    def test_format(self):
        out = f.format_issues(f.parse_items(SAMPLE))
        self.assertIn("1. [octo/hello] Fix typo in README", out)
        self.assertIn("updated: 2026-11-30", out)
        self.assertIn("No matching", f.format_issues([]))

    def test_main_handles_network_error(self):
        orig = f.fetch
        f.fetch = lambda url, token=None: (_ for _ in ()).throw(OSError("offline"))
        try:
            self.assertEqual(f.main(["--language", "go"]), 1)
        finally:
            f.fetch = orig

    def test_main_success(self):
        orig = f.fetch
        f.fetch = lambda url, token=None: SAMPLE
        try:
            self.assertEqual(f.main(["--limit", "5"]), 0)
        finally:
            f.fetch = orig


if __name__ == "__main__":
    unittest.main()
