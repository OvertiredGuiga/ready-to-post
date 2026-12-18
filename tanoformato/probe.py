"""Read a local video with FFprobe and optionally decode it with FFmpeg."""

from __future__ import annotations

import json
import math
import os
import stat
import subprocess
from fractions import Fraction
from pathlib import Path
from typing import Any

# FFmpeg's comma-separated demuxer aliases must intersect this allowlist.
# A playlist, nested manifest or pseudo-media URI is not a supported input,
# even if renamed to .mp4. The protocol allowlist also applies to inputs
# opened by a demuxer and prevents HTTP, HLS and other network access.
_FORMATS = "mov,matroska,webm,avi,mpegts,mpeg,flv,ogg,asf,ivf,mxf"
_INPUT_OPTIONS = ("-protocol_whitelist", "file", "-format_whitelist", _FORMATS)
_PROBE_TIMEOUT = 20
_DECODE_TIMEOUT = 300
_ENTRIES = (
    "format=format_name,duration:"
    "stream=index,codec_type,codec_name,width,height,duration,avg_frame_rate,"
    "r_frame_rate,sample_aspect_ratio:"
    "stream_disposition=attached_pic,default:"
    "stream_tags=rotate:stream_side_data=rotation"
)


_MESSAGES = {
    "network_path": (
        "Escolha um arquivo local, não um caminho de rede.",
        "Choose a local file, not a network path.",
    ),
    "playlist": (
        "Escolha um arquivo de vídeo, não uma lista de reprodução.",
        "Choose a video file, not a playlist.",
    ),
    "regular_file": (
        "Escolha um arquivo de vídeo comum.",
        "Choose a regular video file.",
    ),
    "open_failed": (
        "Não consegui abrir esse arquivo local.",
        "Could not open this local file.",
    ),
    "missing_executable": (
        "{exe} não encontrado. Instale o FFmpeg e tente novamente.",
        "{exe} was not found. Install FFmpeg and try again.",
    ),
    "timeout": (
        "{exe} atingiu o limite de {timeout} segundos. A verificação ficou inconclusiva.",
        "{exe} reached the {timeout}-second time limit. The check was inconclusive.",
    ),
    "execution_failed": (
        "Não consegui executar {exe}: {detail}",
        "Could not run {exe}: {detail}",
    ),
    "probe_failed": (
        "Não consegui ler o vídeo. O formato pode não ser aceito ou o arquivo pode estar danificado.",
        "Could not read the video. The format may not be supported or the file may be damaged.",
    ),
    "decode_failed": (
        "A verificação de reprodução encontrou um erro de decodificação.",
        "The playback check found a decoding error.",
    ),
    "invalid_metadata": (
        "O FFprobe não informou metadados válidos.",
        "FFprobe did not return valid metadata.",
    ),
    "no_video": (
        "O arquivo não tem faixa de vídeo. Uma capa de áudio não conta como vídeo.",
        "This file has no video track. Embedded album art does not count as video.",
    ),
    "invalid_dimensions": (
        "Não consegui determinar as dimensões do vídeo.",
        "Could not determine the video dimensions.",
    ),
    "unknown": ("desconhecido", "unknown"),
}


def _message(lang: str, key: str, **values: object) -> str:
    english = lang.lower().split("-", 1)[0] == "en"
    return _MESSAGES[key][english].format(**values)


class ProbeError(RuntimeError):
    """The file could not be inspected or decoded."""


def _local_file(path: str | os.PathLike[str], *, lang: str) -> Path:
    try:
        source = Path(path).expanduser()
        if os.name == "nt" and (str(source).startswith("\\\\") or source.drive.startswith("\\\\")):
            raise ProbeError(_message(lang, "network_path"))
        if source.suffix.lower() in {".m3u", ".m3u8", ".mpd", ".ffconcat", ".pls"}:
            raise ProbeError(_message(lang, "playlist"))
        # Checking before resolving avoids opening FIFOs, sockets and device nodes.
        if not stat.S_ISREG(source.stat().st_mode):
            raise ProbeError(_message(lang, "regular_file"))
        resolved = source.resolve(strict=True)
        if os.name == "nt" and resolved.drive.startswith("\\\\"):
            raise ProbeError(_message(lang, "network_path"))
        return resolved
    except (OSError, ValueError, RuntimeError) as exc:
        if isinstance(exc, ProbeError):
            raise
        raise ProbeError(_message(lang, "open_failed")) from exc


def _run(executable: str, args: list[str], timeout: int, *, lang: str) -> str:
    try:
        result = subprocess.run(
            [executable, *args],
            shell=False,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise ProbeError(_message(lang, "missing_executable", exe=executable)) from exc
    except subprocess.TimeoutExpired as exc:
        raise ProbeError(_message(lang, "timeout", exe=executable, timeout=timeout)) from exc
    except OSError as exc:
        raise ProbeError(_message(lang, "execution_failed", exe=executable, detail=exc)) from exc
    if result.returncode != 0:
        lines = [line.strip() for line in result.stderr.splitlines() if line.strip()]
        detail = "\n".join(lines[-3:])[:500]
        # Keep FFmpeg's original detail intact for debugging, regardless of UI locale.
        message = _message(lang, "probe_failed" if executable == "ffprobe" else "decode_failed")
        raise ProbeError(f"{message}\n{detail}" if detail else message)
    return result.stdout


def _positive_number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def _ratio(value: Any) -> float | None:
    try:
        return _positive_number(Fraction(str(value).replace(":", "/")))
    except (ValueError, ZeroDivisionError):
        return None


def _rotation(video: dict[str, Any]) -> int:
    # A Display Matrix is authoritative; rotate is the legacy fallback.
    candidates = [
        side.get("rotation")
        for side in video.get("side_data_list", [])
        if isinstance(side, dict)
    ]
    candidates.append(video.get("tags", {}).get("rotate"))
    for value in candidates:
        try:
            angle = float(value)
            if math.isfinite(angle):
                return round(angle) % 360
        except (TypeError, ValueError, OverflowError):
            continue
    return 0


def _pick_stream(streams: list[dict[str, Any]], kind: str) -> dict[str, Any] | None:
    candidates = [
        stream
        for stream in streams
        if stream.get("codec_type") == kind
        and not (kind == "video" and stream.get("disposition", {}).get("attached_pic"))
    ]
    return next(
        (stream for stream in candidates if stream.get("disposition", {}).get("default")),
        candidates[0] if candidates else None,
    )


def probe(path: str | os.PathLike[str], *, lang: str = "pt-BR") -> dict[str, Any]:
    """Describe the primary video, without transcode or access to the network.

    width/height are encoded pixel dimensions rotated for the normal 90/270°
    display matrix. coded_width/coded_height preserve the original numbers;
    display_ratio additionally incorporates sample aspect ratio (anamorphic
    video). Duration is container playback length when known. fps is average
    when reported by the stream; it is not a claim that cadence is constant.
    Pass lang="en" for English user-facing diagnostics.
    """
    source = _local_file(path, lang=lang)
    output = _run(
        "ffprobe",
        [
            "-v", "error", *_INPUT_OPTIONS,
            "-show_entries", _ENTRIES, "-of", "json", "-i", str(source),
        ],
        _PROBE_TIMEOUT,
        lang=lang,
    )
    try:
        payload = json.loads(output)
    except json.JSONDecodeError as exc:
        raise ProbeError(_message(lang, "invalid_metadata")) from exc
    streams = payload.get("streams", [])
    video = _pick_stream(streams, "video")
    if video is None:
        raise ProbeError(_message(lang, "no_video"))
    audio = _pick_stream(streams, "audio")
    try:
        pixel_width = int(video["width"])
        pixel_height = int(video["height"])
        if min(pixel_width, pixel_height) <= 0:
            raise ValueError
    except (KeyError, TypeError, ValueError) as exc:
        raise ProbeError(_message(lang, "invalid_dimensions")) from exc
    rotation = _rotation(video)
    quarter_turn = rotation in {90, 270}
    width, height = (pixel_height, pixel_width) if quarter_turn else (pixel_width, pixel_height)
    sar = _ratio(video.get("sample_aspect_ratio")) or 1.0
    display_ratio = (pixel_width * sar) / pixel_height
    if quarter_turn:
        display_ratio = 1.0 / display_ratio
    media_format = payload.get("format", {})
    duration = _positive_number(media_format.get("duration"))
    if duration is None:
        duration = max(
            (item for stream in (video, audio or {}) if (item := _positive_number(stream.get("duration"))) is not None),
            default=None,
        )
    return {
        "duration": duration,
        "width": width,
        "height": height,
        "fps": _ratio(video.get("avg_frame_rate")) or _ratio(video.get("r_frame_rate")),
        "video_codec": video.get("codec_name") or _message(lang, "unknown"),
        "audio_codec": (audio.get("codec_name") or _message(lang, "unknown")) if audio is not None else None,
        "format": media_format.get("format_name") or _message(lang, "unknown"),
        "rotation": rotation,
        "has_audio": audio is not None,
        "coded_width": pixel_width,
        "coded_height": pixel_height,
        "display_ratio": display_ratio,
    }


def verify_decode(path: str | os.PathLike[str], *, lang: str = "pt-BR") -> None:
    """Decode the local video/audio to a null output, through end-of-file.

    Success means FFmpeg reported no decode error in this check. It does not
    certify audio audibility, visual quality, copyright or platform approval.
    Pass lang="en" for English user-facing diagnostics.
    """
    source = _local_file(path, lang=lang)
    _run(
        "ffmpeg",
        [
            "-hide_banner", "-v", "error", "-nostdin", "-nostats", "-xerror",
            "-abort_on", "empty_output",
            *_INPUT_OPTIONS, "-err_detect", "explode", "-i", str(source),
            "-map", "0:V", "-map", "0:a?", "-f", "null", "-",
        ],
        _DECODE_TIMEOUT,
        lang=lang,
    )
