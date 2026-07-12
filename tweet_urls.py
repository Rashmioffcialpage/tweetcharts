"""Parse and validate X/Twitter post URLs, extracting the numeric tweet ID."""

import re
from dataclasses import dataclass

_TWEET_URL_RE = re.compile(
    r"^https?://(?:www\.)?(?:twitter\.com|x\.com)/[^/]+/status(?:es)?/(\d+)"
)


class InvalidTweetUrlError(ValueError):
    pass


@dataclass(frozen=True)
class ParsedTweetUrl:
    tweet_id: str
    normalized_url: str


def parse_tweet_url(url):
    match = _TWEET_URL_RE.match(url.strip())
    if not match:
        raise InvalidTweetUrlError(
            f"not a recognizable tweet URL: {url!r} "
            "(expected https://x.com/<user>/status/<id> or twitter.com equivalent)"
        )
    tweet_id = match.group(1)
    return ParsedTweetUrl(tweet_id=tweet_id, normalized_url=f"https://x.com/i/status/{tweet_id}")
