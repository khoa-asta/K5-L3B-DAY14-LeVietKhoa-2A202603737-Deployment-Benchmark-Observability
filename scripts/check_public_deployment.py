"""Run the four CP6 HTTP checks without printing or saving the agent API key."""
import argparse
from datetime import datetime, timezone
import getpass
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.parse
import urllib.request


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Never forward a secret header to a redirect destination.
        return None


def validate_url(value: str) -> str:
    parsed = urllib.parse.urlsplit(value)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Use a complete HTTP(S) service URL")
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("The service URL must not contain credentials, query parameters or fragments")
    if parsed.scheme != "https" and parsed.hostname not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("Use HTTPS for a public service; HTTP is allowed only for local verification")
    return value.rstrip("/")


def check_deployment(base_url: str, api_key: str, timeout: float = 30) -> dict:
    base_url = validate_url(base_url)
    if not api_key:
        raise ValueError("AGENT_API_KEY must be nonempty")
    opener = urllib.request.build_opener(NoRedirect())
    cases = [
        ("health", "GET", "/health", False, 200),
        ("ready", "GET", "/ready", False, 200),
        ("ask_without_key", "POST", "/ask", False, 401),
        ("ask_with_key", "POST", "/ask", True, 200),
    ]
    checks = []
    for name, method, path, authenticated, expected in cases:
        headers = {"Content-Type": "application/json"}
        if authenticated:
            headers["X-API-Key"] = api_key
        body = json.dumps({"question": "Hello"}).encode() if method == "POST" else None
        req = urllib.request.Request(base_url + path, data=body, headers=headers, method=method)
        item = {"name": name, "method": method, "path": path, "expected_status": expected}
        try:
            try:
                response = opener.open(req, timeout=timeout)
            except urllib.error.HTTPError as exc:
                response = exc
            with response:
                item["status"] = response.code
                content = response.read(65536).decode("utf-8", errors="replace")
                content = content.replace(api_key, "[REDACTED]")
                try:
                    item["body"] = json.loads(content)
                except json.JSONDecodeError:
                    item["body"] = content
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            item["status"] = 0
            # Record the class, not a potentially sensitive connection string.
            item["error_type"] = type(exc).__name__
        item["passed"] = item["status"] == expected
        checks.append(item)
    return {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "checks": checks,
        "passed": all(item["passed"] for item in checks),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Public agent URL, e.g. https://...up.railway.app")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "reports/cp6/public_checks.json")
    args = parser.parse_args()
    try:
        url = validate_url(args.url)
        if args.timeout <= 0:
            raise ValueError("Timeout must be positive")
    except ValueError as exc:
        parser.error(str(exc))
    key = os.getenv("AGENT_API_KEY", "")
    if not key and sys.stdin.isatty():
        key = getpass.getpass("Agent API key (hidden): ")
    if not key:
        parser.error("Set AGENT_API_KEY in the environment or enter it at the hidden prompt")
    report = check_deployment(url, key, args.timeout)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for item in report["checks"]:
        label = "PASS" if item["passed"] else "FAIL"
        print(f"{label}: {item['method']} {item['path']} ({item['name']}) -> {item['status']}; expected {item['expected_status']}")
    print(f"Saved: {args.out}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
