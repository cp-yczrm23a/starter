#!/usr/bin/env python3
"""Read the text of public X posts from their links, using X's official embed endpoint.
Usage: x_post.py <post-link> [<post-link> ...]
Prints the text of each post, or ONE plain line starting with FAILED if it can't."""
import html, json, re, sys, urllib.parse, urllib.request

def one(url):
    q = urllib.parse.urlencode({"url": url, "omit_script": "1", "dnt": "true"})
    req = urllib.request.Request("https://publish.twitter.com/oembed?" + q,
                                 headers={"User-Agent": "Mozilla/5.0"})
    d = json.load(urllib.request.urlopen(req, timeout=15))
    h = d.get("html", "")
    m = re.search(r"<p[^>]*>(.*?)</p>", h, re.S)
    t = m.group(1) if m else h
    t = re.sub(r"<br\s*/?>", "\n", t)
    t = re.sub(r"<[^>]+>", "", t)
    return html.unescape(t).strip(), d.get("author_name", "")

def main():
    out, bad = [], 0
    for u in sys.argv[1:]:
        u = u.strip().replace("twitter.com", "x.com") if "/status/" in u else u.strip()
        try:
            text, who = one(u)
            out.append(text)
        except Exception:
            bad += 1
    if not out:
        print("FAILED: couldn't read those posts."); return 1
    print("\n\n---\n\n".join(out))
    if bad: print("\n(Some links couldn't be read.)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
