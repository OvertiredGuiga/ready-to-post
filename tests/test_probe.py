"""FFmpeg integration tests. Generated media are small and never leave temp storage."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from tanoformato.probe import ProbeError, probe, verify_decode

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def ffmpeg(*args: str) -> None:
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *args],
        check=True,
        capture_output=True,
        timeout=15,
    )


def make_video(path: Path, *, sound: bool = False) -> None:
    video = ("-f", "lavfi", "-i", "testsrc2=size=64x96:rate=25")
    audio = ("-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000", "-c:a", "aac") if sound else ()
    ffmpeg(*video, *audio, "-c:v", "mpeg4", "-threads", "1", "-t", "0.40", "-movflags", "+faststart", str(path))


@unittest.skipUnless(HAVE_FFMPEG, "FFmpeg e FFprobe são necessários para testar mídia real")
class MediaProbeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory(prefix="tanoformato-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        cls.audio_video = cls.root / "- Ação com áudio 01.mp4"
        cls.silent_video = cls.root / "sem faixa.mp4"
        make_video(cls.audio_video, sound=True)
        make_video(cls.silent_video)

    def test_portrait_with_audio_and_unicode(self) -> None:
        meta = probe(self.audio_video)
        self.assertEqual((meta["width"], meta["height"]), (64, 96))
        self.assertAlmostEqual(meta["duration"], 0.4, delta=0.03)
        self.assertAlmostEqual(meta["fps"], 25)
        self.assertEqual(meta["video_codec"], "mpeg4")
        self.assertEqual(meta["audio_codec"], "aac")
        self.assertTrue(meta["has_audio"])
        self.assertEqual(meta["rotation"], 0)
        self.assertIn("mp4", meta["format"])

    def test_audio_is_optional(self) -> None:
        meta = probe(self.silent_video)
        self.assertFalse(meta["has_audio"])
        self.assertIsNone(meta["audio_codec"])
        self.assertIsNone(verify_decode(self.silent_video))

    def test_decode_does_not_modify_or_create_video_files(self) -> None:
        before = {p.name: hashlib.sha256(p.read_bytes()).digest() for p in self.root.iterdir() if p.is_file()}
        self.assertIsNone(verify_decode(self.audio_video))
        after = {p.name: hashlib.sha256(p.read_bytes()).digest() for p in self.root.iterdir() if p.is_file()}
        self.assertEqual(before, after)

    def test_rotation_is_reflected_in_display_dimensions(self) -> None:
        rotated = self.root / "rotacionado.mp4"
        try:
            ffmpeg("-display_rotation:v:0", "90", "-i", str(self.silent_video), "-c", "copy", str(rotated))
        except subprocess.CalledProcessError as exc:
            if "Unrecognized option" not in exc.stderr.decode(errors="replace"):
                raise
            ffmpeg("-i", str(self.silent_video), "-metadata:s:v:0", "rotate=90", "-c", "copy", str(rotated))
        raw = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "stream_side_data=rotation", str(rotated)],
            text=True,
            timeout=15,
        )
        if "rotation=" not in raw:
            self.skipTest("Esta versão do FFmpeg não escreveu a rotação na fixture")
        meta = probe(rotated)
        self.assertEqual((meta["width"], meta["height"]), (96, 64))
        self.assertIn(meta["rotation"], (90, 270))

    def test_invalid_file_is_not_reported_as_video(self) -> None:
        bad = self.root / "invalido.mp4"
        bad.write_text("isto não é vídeo", encoding="utf-8")
        with self.assertRaises(ProbeError):
            probe(bad)
        with self.assertRaises(ProbeError):
            verify_decode(bad)

    def test_invalid_video_messages_are_localized(self) -> None:
        bad = self.root / "not-a-video.mp4"
        bad.write_bytes(b"Invalid video")
        with self.assertRaisesRegex(ProbeError, "Could not read the video"):
            probe(bad, lang="en")
        with self.assertRaisesRegex(ProbeError, "Não consegui ler o vídeo"):
            probe(bad, lang="pt-BR")
        with self.assertRaisesRegex(ProbeError, "decoding error"):
            verify_decode(bad, lang="en")
        with self.assertRaisesRegex(ProbeError, "erro de decodificação"):
            verify_decode(bad, lang="pt-BR")

    def test_audio_only_is_not_reported_as_video(self) -> None:
        audio_only = self.root / "som.m4a"
        ffmpeg("-f", "lavfi", "-i", "sine=frequency=440", "-t", "0.2", "-c:a", "aac", str(audio_only))
        with self.assertRaises(ProbeError):
            probe(audio_only)

    def test_verify_decode_rejects_truncated_payload_with_readable_header(self) -> None:
        bad = self.root / "truncado com cabeçalho.mp4"
        data = self.audio_video.read_bytes()
        bad.write_bytes(data[: len(data) * 3 // 4])
        # Fast-start stores metadata ahead of the payload, so reading it can
        # succeed even when the later video/audio frames are missing.
        self.assertEqual(probe(bad)["width"], 64)
        with self.assertRaises(ProbeError):
            verify_decode(bad)


class LocalPathTest(unittest.TestCase):
    def test_remote_uri_is_not_passed_to_external_cli(self) -> None:
        with patch("tanoformato.probe.subprocess.run") as run:
            with self.assertRaises(ProbeError):
                probe("https://example.invalid/sample.mp4")
            run.assert_not_called()

    def test_directory_and_playlist_are_rejected_before_spawning_ffmpeg(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            playlist = root / "lista.m3u8"
            playlist.write_text("#EXTM3U\n", encoding="utf-8")
            with patch("tanoformato.probe.subprocess.run") as run:
                for src in (root, playlist):
                    with self.subTest(path=src), self.assertRaises(ProbeError):
                        probe(src)
                run.assert_not_called()

    @unittest.skipUnless(hasattr(os, "mkfifo"), "FIFO só em sistemas POSIX")
    def test_fifo_is_rejected_without_waiting_on_read(self) -> None:
        with tempfile.TemporaryDirectory() as temp, patch("tanoformato.probe.subprocess.run") as run:
            fifo = Path(temp) / "pipe.mp4"
            os.mkfifo(fifo)
            with self.assertRaises(ProbeError):
                verify_decode(fifo)
            run.assert_not_called()

    def test_cli_is_called_without_shell_and_file_protocol_only(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            regular = Path(temp) / "- arquivo com espaços.mp4"
            regular.touch()
            with patch("tanoformato.probe.subprocess.run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = ""
                verify_decode(regular)
                args = run.call_args.args[0]
                self.assertEqual(args[args.index("-protocol_whitelist") + 1], "file")
                self.assertEqual(args[args.index("-i") + 1], str(regular))
                self.assertFalse(run.call_args.kwargs["shell"])
