#!/usr/bin/env python3

"""Fetch a URL and emit Markdown (standalone CLI).

External dependencies: markdownify, readabilipy.simple_json
"""

from __future__ import annotations

import argparse
import gzip
import socket
import sys
import textwrap
import time
import urllib.error
import urllib.request
import zlib
from typing import Optional, Tuple

import markdownify
import readabilipy.simple_json


DEFAULT_USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36"
DEFAULT_ACCEPT_ENCODING = "gzip, deflate"


def extract_content_from_html(html: str) -> str:
    """Extract and convert HTML content to Markdown format."""

    ret = readabilipy.simple_json.simple_json_from_html_string(
        html, use_readability=True
    )
    if not ret.get("content"):
        fallback = markdownify.markdownify(html, heading_style=markdownify.ATX)
        return (
            "<error>Page failed to be simplified from HTML; falling back to full-page conversion.</error>\n\n"
            + fallback
        )
    return markdownify.markdownify(ret["content"], heading_style=markdownify.ATX)


def _decode_body(body: bytes, content_type: str) -> str:
    charset = "utf-8"
    lower = content_type.lower()
    if "charset=" in lower:
        # e.g. text/html; charset=UTF-8
        charset = lower.split("charset=", 1)[1].split(";", 1)[0].strip() or "utf-8"
    try:
        return body.decode(charset, errors="replace")
    except LookupError:
        return body.decode("utf-8", errors="replace")


def fetch_url(
    url: str,
    *,
    user_agent: str,
    proxy_url: Optional[str],
    timeout: float,
    retries: int,
    retry_backoff: float,
    force_raw: bool,
) -> Tuple[str, str]:
    """Fetch the URL and return (content, prefix).

    If the response looks like HTML and force_raw is False, it is simplified and
    converted to Markdown.
    """

    def is_timeout_reason(reason: object) -> bool:
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return True
        # Common cases: "timed out" string or OSError(ETIMEDOUT).
        if isinstance(reason, OSError) and getattr(reason, "errno", None) == 110:
            return True
        if isinstance(reason, str) and "timed out" in reason.lower():
            return True
        return False

    def should_retry_http(status: int) -> bool:
        return status in {408, 425, 429, 500, 502, 503, 504}

    handlers = []
    if proxy_url:
        handlers.append(
            urllib.request.ProxyHandler({"http": proxy_url, "https": proxy_url})
        )
    opener = urllib.request.build_opener(*handlers)

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": user_agent,
            "Accept-Encoding": DEFAULT_ACCEPT_ENCODING,
        },
        method="GET",
    )

    last_exc: BaseException | None = None
    body: bytes
    content_type: str
    content_encoding: str

    for attempt in range(retries + 1):
        if attempt > 0 and retry_backoff > 0:
            time.sleep(retry_backoff * (2 ** (attempt - 1)))

        try:
            with opener.open(req, timeout=timeout) as resp:
                status = getattr(resp, "status", None) or 200
                if status >= 400:
                    if should_retry_http(status) and attempt < retries:
                        last_exc = RuntimeError(
                            f"Failed to fetch {url} - status code {status}"
                        )
                        continue
                    raise RuntimeError(f"Failed to fetch {url} - status code {status}")
                content_type = resp.headers.get("content-type", "")
                content_encoding = resp.headers.get("content-encoding", "")
                body = resp.read()
                break
        except urllib.error.HTTPError as e:
            if should_retry_http(e.code) and attempt < retries:
                last_exc = e
                continue
            raise RuntimeError(f"Failed to fetch {url} - status code {e.code}") from e
        except urllib.error.URLError as e:
            if is_timeout_reason(getattr(e, "reason", None)) and attempt < retries:
                last_exc = e
                continue
            hint = ""
            if is_timeout_reason(getattr(e, "reason", None)):
                hint = " (hint: try --timeout <seconds> or --retries <n>)"
            raise RuntimeError(f"Failed to fetch {url}: {e.reason!r}{hint}") from e
        except TimeoutError as e:
            if attempt < retries:
                last_exc = e
                continue
            raise RuntimeError(
                f"Failed to fetch {url}: {e!r} (hint: try --timeout <seconds> or --retries <n>)"
            ) from e
    else:
        raise RuntimeError(f"Failed to fetch {url}: {last_exc!r}") from last_exc

    enc = content_encoding.lower().strip()
    if enc == "gzip":
        body = gzip.decompress(body)
    elif enc == "deflate":
        try:
            body = zlib.decompress(body)
        except zlib.error:
            # Some servers use raw deflate streams (no zlib wrapper).
            body = zlib.decompress(body, -zlib.MAX_WBITS)

    page_raw = _decode_body(body, content_type)

    is_page_html = (
        "<html" in page_raw[:100].lower()
        or "text/html" in content_type.lower()
        or not content_type
    )

    if is_page_html and not force_raw:
        return extract_content_from_html(page_raw), ""

    prefix = f"Content type {content_type} cannot be simplified to markdown, but here is the raw content:\n"
    return page_raw, prefix


def _truncate(content: str, *, start_index: int, max_length: int) -> str:
    original_length = len(content)
    if start_index >= original_length:
        return "<error>No more content available.</error>"

    truncated_content = content[start_index : start_index + max_length]
    if not truncated_content:
        return "<error>No more content available.</error>"

    actual_len = len(truncated_content)
    remaining = original_length - (start_index + actual_len)
    if actual_len == max_length and remaining > 0:
        next_start = start_index + actual_len
        truncated_content += (
            "\n\n"
            f"<error>Content truncated. Re-run with --start-index {next_start} to get more content.</error>"
        )
    return truncated_content


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="fetch-markdown",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description="Fetch a URL and output Markdown.",
        epilog=textwrap.dedent(
            """
            Examples:
              fetch-markdown --url https://example.com/
              fetch-markdown --raw --url https://example.com/
              fetch-markdown --max-length 5000 --start-index 5000 --url https://example.com/
            """
        ).strip(),
    )

    parser.add_argument("--url", required=True, help="URL to fetch")
    parser.add_argument(
        "--max-length",
        type=int,
        default=5000,
        help="Maximum number of characters to output (default: 5000)",
    )
    parser.add_argument(
        "--start-index",
        type=int,
        default=0,
        help="Start output at this character index (default: 0)",
    )
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Output raw response text (no HTML simplification)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=30.0,
        help="Request timeout in seconds (default: 30)",
    )
    parser.add_argument(
        "--retries",
        type=int,
        default=2,
        help="Number of retries for transient errors/timeouts (default: 2)",
    )
    parser.add_argument(
        "--retry-backoff",
        type=float,
        default=0.5,
        help="Base backoff seconds between retries (default: 0.5)",
    )
    parser.add_argument(
        "--user-agent",
        default=DEFAULT_USER_AGENT,
        help="User-Agent header to send",
    )
    parser.add_argument(
        "--proxy",
        default=None,
        help="Proxy URL to use for both http/https (example: http://localhost:8080)",
    )
    parser.add_argument(
        "--print-url",
        action="store_true",
        help="Print a 'Contents of <url>:' header before the content",
    )
    parser.add_argument(
        "--print-prefix",
        action="store_true",
        help="Print non-HTML prefix message (useful for debugging)",
    )

    args = parser.parse_args(argv)
    if args.max_length <= 0:
        parser.error("--max-length must be > 0")
    if args.start_index < 0:
        parser.error("--start-index must be >= 0")
    if args.retries < 0:
        parser.error("--retries must be >= 0")
    if args.retry_backoff < 0:
        parser.error("--retry-backoff must be >= 0")
    return args


def main(argv: Optional[list[str]] = None) -> int:
    if argv is None:
        argv = sys.argv[1:]

    args = _parse_args(argv)

    try:
        content, prefix = fetch_url(
            args.url,
            user_agent=args.user_agent,
            proxy_url=args.proxy,
            timeout=args.timeout,
            retries=args.retries,
            retry_backoff=args.retry_backoff,
            force_raw=args.raw,
        )
    except Exception as e:
        print(str(e), file=sys.stderr)
        return 1

    content = _truncate(
        content, start_index=args.start_index, max_length=args.max_length
    )

    if args.print_url:
        sys.stdout.write(f"Contents of {args.url}:\n")
    if args.print_prefix and prefix:
        sys.stdout.write(prefix)
    sys.stdout.write(content)

    if not content.endswith("\n"):
        sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
