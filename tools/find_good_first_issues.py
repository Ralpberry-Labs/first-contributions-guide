#!/usr/bin/env python3
"""Find open beginner-friendly GitHub issues using the public GitHub search API.

Standard library only. Works without a token (low rate limit); set GITHUB_TOKEN
for a higher limit.

Examples:
    python3 find_good_first_issues.py --language python
    python3 find_good_first_issues.py --language rust --label "help wanted" --limit 20
    python3 find_good_first_issues.py --language javascript --extra "stars:>500"
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

API_URL = "https://api.github.com/search/issues"
DEFAULT_LABEL = "good first issue"


def build_query(language: str | None = None, label: str = DEFAULT_LABEL,
                no_assignee: bool = True, updated_since: str | None = None,
                extra: str | None = None) -> str:
    """Build a GitHub issue-search query string."""
    if not label or not label.strip():
        raise ValueError("label must not be empty")
    parts = ["is:issue", "is:open", f'label:"{label.strip()}"', "archived:false"]
    if language:
        parts.append(f"language:{language.strip().lower()}")
    if no_assignee:
        parts.append("no:assignee")
    if updated_since:
        parts.append(f"updated:>={updated_since}")
    if extra:
        parts.append(extra.strip())
    return " ".join(parts)


def build_url(query: str, limit: int = 10, sort: str = "updated") -> str:
    """Build the search API URL. GitHub caps per_page at 100."""
    if limit < 1:
        raise ValueError("limit must be at least 1")
    params = {"q": query, "sort": sort, "order": "desc", "per_page": min(limit, 100)}
    return API_URL + "?" + urllib.parse.urlencode(params)


def repo_from_url(repository_url: str) -> str:
    """Turn https://api.github.com/repos/owner/name into owner/name."""
    marker = "/repos/"
    idx = repository_url.find(marker)
    if idx == -1:
        return repository_url
    return repository_url[idx + len(marker):].strip("/")


def parse_items(payload: dict) -> list[dict]:
    """Extract the fields we care about from a search API response."""
    issues = []
    for item in payload.get("items", []):
        if "pull_request" in item:  # search can return PRs; skip them
            continue
        issues.append({
            "repo": repo_from_url(item.get("repository_url", "")),
            "title": (item.get("title") or "").strip(),
            "url": item.get("html_url", ""),
            "comments": item.get("comments", 0),
            "labels": [lbl.get("name", "") for lbl in item.get("labels", [])],
            "updated_at": item.get("updated_at", ""),
        })
    return issues


def format_issues(issues: list[dict]) -> str:
    """Render issues as a readable plain-text list."""
    if not issues:
        return "No matching issues found. Try another language or label."
    lines = []
    for i, issue in enumerate(issues, 1):
        date = issue["updated_at"][:10]
        lines.append(f"{i}. [{issue['repo']}] {issue['title']}")
        lines.append(f"   {issue['url']}  (comments: {issue['comments']}, updated: {date})")
    return "\n".join(lines)


def fetch(url: str, token: str | None = None) -> dict:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "good-first-issue-finder"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Find beginner-friendly GitHub issues.")
    p.add_argument("--language", help="e.g. python, javascript, rust, go")
    p.add_argument("--label", default=DEFAULT_LABEL, help='default: "good first issue"')
    p.add_argument("--limit", type=int, default=10)
    p.add_argument("--updated-since", help="YYYY-MM-DD, only issues updated since then")
    p.add_argument("--include-assigned", action="store_true", help="include issues someone already took")
    p.add_argument("--extra", help='extra search qualifiers, e.g. "stars:>500"')
    args = p.parse_args(argv)

    query = build_query(args.language, args.label, not args.include_assigned,
                        args.updated_since, args.extra)
    url = build_url(query, args.limit)
    try:
        payload = fetch(url, os.environ.get("GITHUB_TOKEN"))
    except Exception as exc:  # network errors, rate limits
        print(f"Request failed: {exc}", file=sys.stderr)
        return 1
    print(f"Query: {query}\n")
    print(format_issues(parse_items(payload)[: args.limit]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
