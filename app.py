"""
Web UI: paste a tweet URL, extract its images, parse each one (OCR +
table reconstruction), and show per-image markdown/table results --
mirrors the original's "enter tweet URL, click Parse Tweet, review
per-image results" flow, minus the LlamaCloud API key step (this uses
local OCR instead, see DESIGN.md).
"""

from flask import Flask, jsonify, request, send_from_directory

from chart_parser import parse_image_url
from tweet_media import TweetMediaError, extract_tweet_images
from tweet_urls import InvalidTweetUrlError

app = Flask(__name__, static_folder="static", static_url_path="")


@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.route("/api/parse", methods=["POST"])
def parse_tweet():
    body = request.get_json(force=True)
    tweet_url = (body.get("tweet_url") or "").strip()
    if not tweet_url:
        return jsonify({"error": "tweet_url is required"}), 400

    try:
        media = extract_tweet_images(tweet_url)
    except InvalidTweetUrlError as e:
        return jsonify({"error": str(e)}), 422
    except TweetMediaError as e:
        return jsonify({"error": str(e)}), 404

    results = []
    for image_url in media["image_urls"]:
        try:
            results.append(parse_image_url(image_url))
        except Exception as e:
            results.append({"image_url": image_url, "error": str(e)})

    return jsonify(
        {
            "tweet_id": media["tweet_id"],
            "source": media["source"],
            "warnings": media["warnings"],
            "results": results,
        }
    )


if __name__ == "__main__":
    app.run(debug=True, port=5200)
