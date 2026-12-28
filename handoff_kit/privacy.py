"""Local warnings for common secrets and personal data. Never return matched text."""

import re
import unicodedata

# Use bounded repetitions where alternatives can overlap or scanning can restart
# inside long tokens. The caller also limits input size before parsing it.
_PATTERNS = {
    "API token": re.compile(
        r"(?i)(?<![a-z0-9])(?:sk-|gh[pousr]_|github_pat_|glpat-|xox[baprs]-|"
        r"(?:sk|rk)_(?:live|test)_|AIza|npm_|hf_)[\w-]{10,}"
        r"|(?:AKIA|ASIA)[A-Z0-9]{16}"
        r"|(?<![\w-])eyJ[\w-]{5,}\.[\w-]{4,}\.[\w-]{4,}"
    ),
    "private key": re.compile(r"(?i)-----BEGIN (?:[\w-]+ ){0,4}PRIVATE KEY-----"),
    "authorization": re.compile(
        r"(?i)\bbearer\s+(?!tokens?[.,;:]?(?:\s|$))[\w./+=~-]+"
    ),
    "credential assignment": re.compile(
        r"(?i)(?:(?<![a-z0-9])|(?-i:(?<=[a-z])(?=[A-Z])))"
        r"(?:api[ _-]?key|(?:access|private|secret|account)[ _-]?key(?:[ _-]?id)?"
        r"|token|pass(?:word|wd|phrase)|pwd|secret|clientsecret|accesstoken|authtoken"
        r"|sharedaccesssignature|sessionid|session[ _-]?cookie|authorization)"
        r"""["']?\s*[:=]\s*(?:["']\s*)?[^\s"',;}\]]"""
        r"|\B--(?:password|token|api-key|secret)\s+\S"
    ),
    "URL credentials": re.compile(
        r"(?i)\b[a-z][a-z0-9+.-]{0,31}://[^\s/?#@]+@"
        # Signed links can grant access on their own. Skip short examples like ?sig=demo.
        r"|[?&](?:x-amz-signature|x-goog-signature|signature|sig)=[a-z0-9._~%+/=-]{16,}"
    ),
    "email": re.compile(r"[\w.+%'-]{1,64}@(?:[\w-]+\.)+[\w-]{2,}"),
    "user path": re.compile(
        r"""(?i)(?:\b[a-z]:[\\/]+Users|(?<![\w.-])/(?:home|Users))[\\/]+[^\s\\/"']"""
    ),
    "personal identifier": re.compile(r"(?<!\w)\d{3}-\d{2}-\d{4}(?!\w)"),
}

# Timestamps next to durations in test summaries can otherwise look like phones.
_DATE = re.compile(r"(?<!\d)(?:19|20)\d{2}[-/]\d{2}[-/]\d{2}(?!\d)")
_NUMBER = re.compile(r"(?<!\w)(?:\+|\()?\d(?:[() .-]{0,3}\d){9,18}(?!\w)")


def has_link(text: str) -> bool:
    """Exclude even short signed URLs from automatic records and lookup output."""
    return bool(re.search(r"(?i)://|[?&](?:x-amz-signature|x-goog-signature|sig(?:nature)?)=",
                          unicodedata.normalize("NFKC", text)))


def scan(text: str) -> list[str]:
    """Find likely sensitive data in a decoded string. This is a heuristic."""
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    found = {name for name, pattern in _PATTERNS.items() if pattern.search(text)}
    for match in _NUMBER.finditer(_DATE.sub("/", text)):
        digits = sum(c.isdecimal() for c in match.group())
        if digits <= 15:
            found.add("phone")
        if digits >= 13:
            # Include invalid and test card numbers to avoid relying on checksums.
            found.add("payment card")
    return sorted(found)
