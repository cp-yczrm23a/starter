#!/usr/bin/env python3
"""Find a creator's outlier videos: views >= 3x their own median.
Usage: outliers.py <channel link> [more links] [--window 30] [--tab shorts|videos] [--min 3]
       outliers.py --niche "topic words" [--channels 5] [--window 30] [--tab shorts|videos]
         (finds the channels that make videos about the niche, then scans each one)
Prints JSON. If yt-dlp can't run or returns nothing, prints {"error": "..."} so the
command can fall back to web search and call the numbers 'rough'."""
import json, statistics, sys, datetime, warnings
warnings.filterwarnings("ignore")

def one(url, window, tab):
    import yt_dlp
    base = url.rstrip("/")
    tab = tab or "videos"
    if tab and not base.endswith(("/shorts", "/videos")) and "youtube.com" in base:
        base += "/" + tab
    opts = {"quiet": True, "no_warnings": True, "extract_flat": "in_playlist",
            "playlistend": window, "skip_download": True, "socket_timeout": 20}
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(base, download=False)
    rows = []
    for e in (info.get("entries") or []):
        if e and e.get("view_count") is not None:
            rows.append({"title": e.get("title"), "views": e["view_count"],
                         "url": e.get("url") or e.get("webpage_url"),
                         "date": e.get("upload_date")})
    return info.get("channel") or info.get("uploader") or url, rows

def find_channels(query, n):
    import yt_dlp, collections
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True, "socket_timeout": 20}
    found = collections.OrderedDict()
    with yt_dlp.YoutubeDL(opts) as y:
        for q in [query, query + " tips", query + " mistakes"]:
            try: info = y.extract_info(f"ytsearch25:{q}", download=False)
            except Exception: continue
            for e in info.get("entries") or []:
                u, name = e.get("channel_url"), e.get("channel")
                if u and name:
                    c = found.setdefault(u, {"name": name, "hits": 0, "views": 0})
                    c["hits"] += 1; c["views"] += e.get("view_count") or 0
    ranked = sorted(found.items(), key=lambda kv: (-kv[1]["hits"], -kv[1]["views"]))
    return [u for u, _ in ranked[:n]]

def niche_long(query, mn):
    import yt_dlp
    opts = {"quiet": True, "no_warnings": True, "extract_flat": True, "skip_download": True, "socket_timeout": 20}
    seen, rows = set(), []
    with yt_dlp.YoutubeDL(opts) as y:
        for q in [query, query + " tips", query + " mistakes", query + " for beginners"]:
            try: info = y.extract_info(f"ytsearch25:{q}", download=False)
            except Exception: continue
            for e in info.get("entries") or []:
                if e and e.get("view_count") is not None and e.get("url") not in seen:
                    seen.add(e.get("url"))
                    rows.append({"title": e.get("title"), "views": e["view_count"], "url": e.get("url"),
                                 "channel": e.get("channel"), "channel_url": e.get("channel_url")})
    if len(rows) < 12:
        return [{"channel": "niche search", "error": "not enough results"}]
    med = statistics.median(r["views"] for r in rows)
    hits = [{**r, "times_usual": round(r["views"] / med, 1), "rough": True} for r in rows if med and r["views"] >= mn * med]
    return [{"channel": "videos on this topic", "window": f"{len(rows)} search results",
             "median_views": med, "note": "rough: compared with other videos on this topic, not each creator's own usual",
             "outliers": sorted(hits, key=lambda h: -h["times_usual"])}]

def main():
    a = sys.argv[1:]; g = lambda k, d: a[a.index(k) + 1] if k in a else d
    window, tab, mn = int(g("--window", 30)), g("--tab", None), float(g("--min", 3))
    links = [x for i, x in enumerate(a) if x.startswith("http")]
    if "--niche" in a:
        q = g("--niche", "")
        if tab == "videos":      # YouTube hides long-video view counts from this tool; use search results, marked rough
            print(json.dumps(niche_long(q, mn), indent=1)); return
        links = find_channels(q, int(g("--channels", 5)))
        tab = tab or "shorts"
    out = []
    for u in links:
        try:
            name, rows = one(u, window, tab)
        except Exception as ex:
            out.append({"channel": u, "error": "could not read this channel"}); continue
        if len(rows) < 8:
            out.append({"channel": name, "error": "not enough view counts to find a usual level"}); continue
        med = statistics.median(r["views"] for r in rows)
        hits = []
        for r in rows:
            if med and r["views"] >= mn * med:
                age = None
                if r["date"]:
                    try:
                        age = (datetime.date.today() - datetime.datetime.strptime(r["date"], "%Y%m%d").date()).days
                    except Exception: pass
                hits.append({**r, "times_usual": round(r["views"] / med, 1),
                             "still_climbing": (age is not None and age < 14)})
        out.append({"channel": name, "window": f"last {len(rows)} videos", "median_views": med,
                    "outliers": sorted(hits, key=lambda h: -h["times_usual"])})
    print(json.dumps(out, indent=1))

if __name__ == "__main__":
    main()
