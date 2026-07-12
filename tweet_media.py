"""
Extract photo URLs from a tweet, using only free, unauthenticated public
endpoints -- no Twitter/X API key required. Tries a syndication endpoint
(used by Twitter's own embedded-tweet widgets) first, then falls back to
the fxtwitter public API, then raw HTML meta-tag scraping.
"""

import re

import requests

from tweet_urls import parse_tweet_url

_HEADERS = {"User-Agent": "Mozilla/5.0"}


class TweetMediaError(Exception):
    pass


def extract_tweet_images(tweet_url, timeout=15):
    parsed = parse_tweet_url(tweet_url)
    warnings = []

    for extractor, source_name in (
        (_extract_via_syndication, "syndication"),
        (_extract_via_fxtwitter, "fxtwitter"),
        (_extract_via_html_meta, "html_meta"),
    ):
        try:
            urls = extractor(parsed, timeout)
        except requests.RequestException as e:
            warnings.append(f"{source_name} extractor failed: {e}")
            continue
        if urls:
            return {
                "tweet_id": parsed.tweet_id,
                "normalized_url": parsed.normalized_url,
                "image_urls": urls,
                "source": source_name,
                "warnings": warnings,
            }
        warnings.append(f"{source_name} returned no photo media")

    raise TweetMediaError(f"no image media found for tweet {parsed.tweet_id} ({'; '.join(warnings)})")


def _dedupe(urls):
    seen, out = set(), []
    for u in urls:
        if u and u not in seen:
            seen.add(u)
            out.append(u)
    return out


def _extract_via_syndication(parsed, timeout):
    resp = requests.get(
        "https://cdn.syndication.twimg.com/tweet-result",
        params={"id": parsed.tweet_id},
        headers=_HEADERS,
        timeout=timeout,
    )
    if resp.status_code >= 400:
        return []
    payload = resp.json()
    urls = []
    for media in payload.get("mediaDetails", []):
        if media.get("type") == "photo":
            urls.append(media.get("media_url_https") or media.get("media_url"))
    return _dedupe(urls)


def _extract_via_fxtwitter(parsed, timeout):
    resp = requests.get(
        f"https://api.fxtwitter.com/status/{parsed.tweet_id}", headers=_HEADERS, timeout=timeout
    )
    if resp.status_code >= 400:
        return []
    payload = resp.json()
    tweet = payload.get("tweet") or {}
    media = tweet.get("media") or {}
    urls = [p.get("url") for p in media.get("photos", []) if isinstance(p, dict)]
    return _dedupe(urls)


def _extract_via_html_meta(parsed, timeout):
    resp = requests.get(parsed.normalized_url, headers=_HEADERS, timeout=timeout)
    if resp.status_code >= 400:
        return []
    matches = re.findall(r"https://pbs\.twimg\.com/media/[A-Za-z0-9_\-]+(?:\?[^\"'\s<>]+)?", resp.text)
    return _dedupe(matches)
