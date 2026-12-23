"""Run from the repo root:  python3 -m unittest discover tests"""
import contextlib
import copy
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from html.parser import HTMLParser
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "cmo-plusplus-ad-intel")
sys.path.insert(0, os.path.join(SKILL, "scripts"))
import budget  # noqa: E402
import build_report as br  # noqa: E402
import fetch_images as fi  # noqa: E402

with open(os.path.join(SKILL, "assets", "report-data.example.json"), encoding="utf-8") as f:
    EXAMPLE = json.load(f)
with open(os.path.join(ROOT, "demo", "skincare.json"), encoding="utf-8") as f:
    DEMO = json.load(f)
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 64
ATTACKS = ['</style><script>alert(1)</script>', '</title><img src=x onerror=alert(1)>',
           '"><svg onload=alert(1)>', "' onmouseover='alert(1)", "<!--", "{{x}} @MAIN@ \\u003c"]


def quiet(fn, *args):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*args)


class Tags(HTMLParser):
    def __init__(self, page):
        super().__init__()
        self.tags = []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))


class Report(unittest.TestCase):
    def build(self, data, public=False, folder=None):
        return br.build(data, br.Images(folder, None), public)

    def assert_inert(self, page):
        allowed = {"html", "head", "meta", "title", "link", "style", "body", "nav", "a", "b", "span", "div", "main", "header",
                   "h1", "h2", "h3", "em", "p", "section", "i", "br", "figure", "figcaption", "input", "label",
                   "q", "footer", "details", "summary", "img", "u"}
        for tag, attrs in Tags(page).tags:
            self.assertIn(tag, allowed)
            for name, value in attrs.items():
                self.assertFalse(name.startswith("on") or name == "style", (tag, name))
                if name in ("href", "src"):
                    self.assertRegex(value, r"^(https://|mailto:|#|data:image/(jpeg|png|webp);base64,|img/)")
        self.assertEqual(page.count("</style>"), 1)
        self.assertIn("script-src &#x27;none&#x27;", page)

    def test_example_builds_for_all_three_libraries(self):
        page = self.build(EXAMPLE)
        self.assert_inert(page)
        for host in ("facebook.com/ads/library", "linkedin.com/ad-library/detail", "adstransparency.google.com/advertiser"):
            self.assertIn(host, page)
        self.assertIn("noindex", page)
        self.assertNotIn("CMO", page)
        self.assertNotIn("googleapis", page)

    def test_hostile_text_stays_text(self):
        def poison(node, attack):
            if isinstance(node, dict):
                return {k: v if k in ("brand", "name", "id", "library", "url", "main", "accent", "image", "cover", "suffix")
                        else poison(v, attack) for k, v in node.items()}
            if isinstance(node, list):
                return [poison(v, attack) for v in node]
            return attack if isinstance(node, str) else node
        for attack in ATTACKS:
            data = poison(copy.deepcopy(EXAMPLE), attack)
            names = [attack, attack + "2", attack + "3"]
            for brand, name in zip(data["brands"], names):
                brand["name"] = name
            for i, ad in enumerate(data["ads"]):
                ad["brand"] = names[i]
            data["claims"][0]["brand"] = names[2]
            self.assert_inert(self.build(data))

    def test_labels_do_not_assume_meta(self):
        data = copy.deepcopy(EXAMPLE)
        data["brands"][0]["mix"] = {}
        data["brands"][1]["mix"] = {"corporate": 90}
        page = self.build(data)
        self.assertIn("No ads found", page)
        self.assertNotIn("Meta ad", page)

    def test_bad_values_are_refused(self):
        cases = [
            lambda d: d["ads"][0].update(hook="5"), lambda d: d["ads"][0].update(hook=True),
            lambda d: d["ads"][0].update(offer=9), lambda d: d["ads"][0].update(cta=2.5),
            lambda d: d["ads"][0].update(id="1&x=<"), lambda d: d["ads"][0].update(id="1" * 40),
            lambda d: d["ads"][0].update(library="evil"), lambda d: d["ads"][0].update(library=["meta"]),
            lambda d: d["ads"][2].update(id="AR1/../../x"), lambda d: d["ads"][0].update(extra=1),
            lambda d: d["ads"][0].update(brand="Nobody"), lambda d: d["ads"][0].update(image="../secret"),
            lambda d: d["ads"][0].update(image="missing"), lambda d: d.update(surprise=1),
            lambda d: d["brands"][0]["mix"].update(offer=10 ** 9), lambda d: d["brands"][0]["mix"].update(x=1),
            lambda d: d["brands"][0].update(longest_days="9;}"), lambda d: d["branding"].update(main="red;}body{"),
            lambda d: d["branding"].update(google_fonts="yes"), lambda d: d["branding"].update(url="javascript:alert(1)"),
            lambda d: d["gap"].update(links=[{"label": "x", "url": "JavaScript:alert(1)"}]),
            lambda d: d["gap"].update(links=[{"label": "x", "url": "data:text/html,hi"}]),
            lambda d: d["gap"].update(links=[{"label": "x", "url": "https://a.com/\"onclick=1"}]),
        ]
        for i, change in enumerate(cases):
            data = copy.deepcopy(EXAMPLE)
            change(data)
            with self.assertRaises(br.Bad, msg="case %d" % i):
                self.build(data)

    def test_demo_builds_both_ways_and_refuses_fake_images(self):
        images = os.path.join(ROOT, "docs", "img")
        with tempfile.TemporaryDirectory() as tmp:
            self.assert_inert(self.build(DEMO, folder=images))
            out = os.path.join(tmp, "report.html")
            data = os.path.join(ROOT, "demo", "skincare.json")
            self.assertEqual(quiet(br.main, [data, "--images", images, "--out", out]), 0)
            self.assertEqual(quiet(br.main, [data, "--images", images, "--out", out]), 2)  # no silent overwrite
            fake = os.path.join(tmp, "img")
            shutil.copytree(images, fake)
            with open(os.path.join(fake, "dk-cica.jpg"), "w") as f:
                f.write("<svg onload=alert(1)>")
            with self.assertRaises(br.Bad):
                self.build(DEMO, folder=fake)

    def test_unfilled_example_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(SKILL, "assets", "report-data.example.json")
            self.assertEqual(quiet(br.main, [path, "--out", os.path.join(tmp, "r.html")]), 2)


class Download(unittest.TestCase):
    def test_only_allowed_links(self):
        for ok in ("https://scontent.xx.fbcdn.net/a.jpg?x=1", "https://media.licdn.com/dms/image/v2/a"):
            self.assertTrue(fi.allowed(ok), ok)
        for bad in ("http://scontent.fbcdn.net/a", "https://fbcdn.net.evil.com/a", "https://evilfbcdn.net/a",
                    "https://x.fbcdn.net@evil.com/a", "https://u@x.fbcdn.net/a", "https://x.fbcdn.net:8443/a",
                    "https://evil.licdn.com/a", "file:///etc/passwd", "https://x.fbcdn.net/a\nb",
                    "https://evil.com\\@x.fbcdn.net/a", "https://[x/a", None, 5):
            self.assertFalse(fi.allowed(bad), bad)

    def test_redirect_elsewhere_is_blocked(self):
        with self.assertRaises(fi.urllib.error.URLError):
            fi.SameHosts().redirect_request(None, None, 302, "", {}, "http://169.254.169.254/")

    def test_content_size_and_name_checks(self):
        replies = {"good": JPEG, "html": b"<html>expired</html>", "big": JPEG + b"0" * fi.MAX_BYTES}

        class Opener:
            def open(self, req, timeout):
                return contextlib.closing(io.BytesIO(replies[req.full_url.rsplit("/", 1)[1]]))
        links = {k: "https://x.fbcdn.net/" + k for k in replies}
        links.update({"../up": "https://x.fbcdn.net/good", "con": "https://x.fbcdn.net/good"})
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(fi.urllib.request, "build_opener", lambda *a: Opener()):
            listing, out = os.path.join(tmp, "images.json"), os.path.join(tmp, "img")
            with open(listing, "w") as f:
                json.dump(links, f)
            self.assertEqual(quiet(fi.main, [listing, out]), 1)
            self.assertEqual(os.listdir(out), ["good.jpg"])


class Certificates(unittest.TestCase):
    def test_checking_is_on_and_certificates_are_loaded(self):
        context = fi.tls_context()
        self.assertEqual(context.verify_mode, fi.ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)


class Budget(unittest.TestCase):
    def test_total_cannot_be_passed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "run", "budget.json")

            def run(*args):
                return quiet(budget.main, ["--file", path] + list(args))
            self.assertEqual(run("reserve", "a", "1"), 2)            # nothing confirmed
            self.assertEqual(run("start", "--total", "3"), 2)        # no confirmation
            self.assertEqual(run("start", "--total", "3", "--user-confirmed"), 0)
            self.assertEqual(run("start", "--total", "9", "--user-confirmed"), 2)
            self.assertEqual(run("reserve", "a", "2"), 0)
            self.assertEqual(run("reserve", "a", "0.5"), 2)          # same name
            self.assertEqual(run("reserve", "b", "1.01"), 2)         # would pass the total
            self.assertEqual(run("settle", "a", "1.20"), 0)
            self.assertEqual(run("reserve", "b", "1.80"), 0)         # exactly what is left
            self.assertEqual(run("reserve", "c", "0.01"), 2)
            self.assertEqual(run("settle", "b", "2.50"), 2)          # overspend is reported
            self.assertEqual(run("extend", "--total", "5"), 2)
            self.assertEqual(run("extend", "--total", "2", "--user-confirmed"), 2)
            self.assertEqual(run("extend", "--total", "5", "--user-confirmed"), 0)
            with open(path) as f:
                self.assertEqual(len(json.load(f)["runs"]), 2)       # history kept
            for bad in ("NaN", "-1", "inf", "abc"):
                with self.assertRaises(SystemExit):
                    run("reserve", "d", bad)


if __name__ == "__main__":
    unittest.main()
