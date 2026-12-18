"""Verify that platform profiles keep technical checks separate from monetization."""

from __future__ import annotations

from datetime import date
from urllib.parse import urlparse
import unittest

from tanoformato.rules import evaluate

GOOD = {
    "duration": 45.0,
    "width": 1080,
    "height": 1920,
    "fps": 30.0,
    "video_codec": "h264",
    "audio_codec": "aac",
    "format": "mov,mp4",
    "rotation": 0,
    "has_audio": True,
}


def reports(**changes: object) -> dict[str, dict]:
    return {card["platform"]: card for card in evaluate({**GOOD, **changes})}


class PlatformRulesTest(unittest.TestCase):
    def test_three_profiles_with_dated_sources_and_no_approval(self) -> None:
        data = reports()
        self.assertEqual(set(data), {"TikTok", "Instagram", "YouTube"})
        for card in data.values():
            with self.subTest(platform=card["platform"]):
                self.assertEqual(urlparse(card["source"]).scheme, "https")
                date.fromisoformat(card["checked_on"])
                self.assertIn("não verificada", card["monetization"].lower())
                for check in card["checks"]:
                    self.assertIn(check["status"], {"ok", "warning", "error", "info"})
                    self.assertTrue(check["text"])

    def test_a_45_second_clip_has_three_different_scoped_checks(self) -> None:
        data = reports()
        self.assertEqual(data["TikTok"]["checks"][0]["status"], "error")
        self.assertIn("Creator Rewards", data["TikTok"]["checks"][0]["text"])
        self.assertEqual(data["Instagram"]["checks"][0]["status"], "ok")
        self.assertIn("9:16", data["Instagram"]["checks"][0]["text"])
        self.assertEqual([ch["status"] for ch in data["YouTube"]["checks"][:2]], ["ok", "ok"])

    def test_tiktok_duration_edges(self) -> None:
        for seconds, expected in [(59.99, "error"), (60.0, "warning"), (60.01, "ok")]:
            with self.subTest(seconds=seconds):
                card = reports(duration=seconds)["TikTok"]
                self.assertEqual(card["checks"][0]["status"], expected)
                self.assertIn("não verificada", card["monetization"].lower())

    def test_shorts_duration_edges_and_conditional_content_id(self) -> None:
        for seconds, status, warn in [(60.0, "ok", False), (60.01, "ok", True), (180.0, "ok", True), (180.01, "error", False)]:
            with self.subTest(seconds=seconds):
                card = reports(duration=seconds)["YouTube"]
                self.assertEqual(card["checks"][0]["status"], status)
                conditional = [ch for ch in card["checks"] if "content id" in ch["text"].lower()]
                self.assertEqual(bool(conditional), warn)
                if warn:
                    self.assertEqual(conditional[0]["status"], "warning")
                    self.assertIn("ativa", conditional[0]["text"].lower())

    def test_aspect_ratio_reels_recommendation_vs_shorts_requirement(self) -> None:
        square = reports(width=1080, height=1080)
        self.assertEqual(square["Instagram"]["checks"][0]["status"], "warning")
        self.assertEqual(square["YouTube"]["checks"][1]["status"], "ok")
        wide = reports(width=1920, height=1080)
        self.assertEqual(wide["Instagram"]["checks"][0]["status"], "warning")
        self.assertEqual(wide["YouTube"]["checks"][1]["status"], "error")

    def test_reels_long_video_and_silence_are_not_publication_errors(self) -> None:
        checks = reports(duration=180.01, has_audio=False)["Instagram"]["checks"]
        self.assertTrue(any(ch["status"] == "warning" for ch in checks))
        self.assertTrue(any(ch["status"] == "info" and "áudio" in ch["text"].lower() for ch in checks))
        self.assertFalse(any(ch["status"] == "error" for ch in checks))

    def test_missing_dimensions_and_duration_are_unknown(self) -> None:
        for duration in [None, 0, float("nan"), float("inf"), True]:
            with self.subTest(duration=duration):
                data = reports(duration=duration, width=None, height=None, video_codec=None, has_audio=None)
                self.assertEqual(data["TikTok"]["checks"][0]["status"], "info")
                self.assertEqual(data["Instagram"]["checks"][0]["status"], "info")
                self.assertEqual([ch["status"] for ch in data["YouTube"]["checks"][:2]], ["info", "info"])

    def test_other_video_codec_is_not_treated_as_an_upload_block(self) -> None:
        card = reports(video_codec="hevc")["YouTube"]
        self.assertFalse(any(ch["status"] == "error" for ch in card["checks"]))
        self.assertTrue(any("h.264" in ch["text"].lower() for ch in card["checks"]))

    def test_anamorphic_stream_uses_display_proportion_when_available(self) -> None:
        # 1920×1080 storage is not necessarily a horizontal displayed video.
        data = reports(width=1920, height=1080, display_ratio=9 / 16)
        self.assertEqual(data["Instagram"]["checks"][0]["status"], "ok")
        self.assertEqual(data["YouTube"]["checks"][1]["status"], "ok")

    def test_english_and_pt_br_keep_identical_verdicts_at_key_boundaries(self) -> None:
        all_durations = [None, 45.0, 59.99, 60.0, 60.01, 180.0, 180.01]
        formats = [(1080, 1920), (1080, 1080), (1920, 1080), (None, None)]
        for duration in all_durations:
            for width, height in formats:
                with self.subTest(duration=duration, width=width, height=height):
                    meta = {**GOOD, "duration": duration, "width": width, "height": height, "has_audio": False}
                    pt = evaluate(meta, lang="pt-BR")
                    en = evaluate(meta, lang="en")
                    self.assertEqual([profile["platform"] for profile in pt], [profile["platform"] for profile in en])
                    for pt_profile, en_profile in zip(pt, en):
                        self.assertEqual(pt_profile["checked_on"], en_profile["checked_on"])
                        self.assertEqual(urlparse(en_profile["source"]).scheme, "https")
                        self.assertEqual([check["status"] for check in pt_profile["checks"]],
                                         [check["status"] for check in en_profile["checks"]])
                        self.assertTrue(all(check["text"] for check in en_profile["checks"]))
                        self.assertIn("not verified", en_profile["monetization"].lower())
                        self.assertNotEqual(pt_profile["monetization"], en_profile["monetization"])
