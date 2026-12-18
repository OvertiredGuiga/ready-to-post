"""Deterministic local checks for manually published short videos.

Profiles answer narrow questions about the file, never whether the account,
content or upload will actually qualify for monetization.
"""

from math import isclose, isfinite
from typing import Mapping, TypedDict

CHECKED_ON = "2026-12-18"

TIKTOK = "https://support.tiktok.com/pt_BR/business-and-creator/creator-rewards-program/how-is-the-creator-rewards-program-different-from-the-tiktok-creator-fund"
TIKTOK_ONE_MINUTE = "https://support.tiktok.com/en/business-and-creator/tiktok-creator-fund-us/who-is-eligible-us"
REELS = "https://srt.facebook.com/help/instagram/2720958398006062"
REELS_CREATIVE = "https://www.facebook.com/business/learn/lessons/create-fb-ig-reels"
REELS_GIFTS = "https://about.fb.com/news/2023/02/earn-money-on-instagram-with-gifts/"
SHORTS = "https://support.google.com/youtube/answer/15424877?hl=pt-BR"
SHORTS_MONEY = "https://support.google.com/youtube/answer/12504220?hl=pt-BR"
YOUTUBE_ENCODING = "https://support.google.com/youtube/answer/1722171?hl=pt-BR"


class Check(TypedDict):
    status: str
    text: str


class Profile(TypedDict):
    platform: str
    label: str
    checks: list[Check]
    monetization: str
    source: str
    checked_on: str


def _positive(value: object) -> float | None:
    if not isinstance(value, (int, float, str)) or isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (ValueError, OverflowError):
        return None
    return result if isfinite(result) and result > 0 else None


def _text(english: bool, pt: str, en: str) -> str:
    return en if english else pt


def _check(status: str, english: bool, pt: str, en: str) -> Check:
    return {"status": status, "text": _text(english, pt, en)}


def _profile(
    platform: str, label: str, checks: list[Check], monetization: str, source: str
) -> Profile:
    return {
        "platform": platform,
        "label": label,
        "checks": checks,
        "monetization": monetization,
        "source": source,
        "checked_on": CHECKED_ON,
    }


def _tiktok(duration: float | None, english: bool) -> Profile:
    if duration is None:
        time = _check(
            "info", english,
            "Duração desconhecida: não foi possível verificar o requisito do Creator Rewards.",
            "Unknown duration: could not check the Creator Rewards length requirement.",
        )
    elif duration < 60:
        time = _check(
            "error", english,
            "Abaixo de 60 s: não atende à duração do Creator Rewards. Isso não impede publicar.",
            "Under 60 seconds: does not meet the Creator Rewards length requirement. You can still post it.",
        )
    elif duration == 60:
        time = _check(
            "warning", english,
            "60 s exatos: as páginas oficiais divergem sobre esse limite. Use uma pequena margem acima de 1 min.",
            "Exactly 60 seconds: TikTok's official pages differ on this cutoff. Leave a small margin above 1 minute.",
        )
    else:
        time = _check(
            "ok", english,
            "Mais de 1 min: atende ao requisito de duração do Creator Rewards.",
            "Over 1 minute: meets the Creator Rewards length requirement.",
        )
    return _profile(
        "TikTok",
        "Creator Rewards",
        [
            time,
            _check(
                "info", english,
                "Este cartão não verifica a aceitação de um upload no TikTok.",
                "This check does not determine whether TikTok will accept the upload.",
            ),
        ],
        _text(
            english,
            "Não verificada. Confira no TikTok Studio a participação no programa, originalidade e visualizações qualificadas.",
            "Not verified. Check program participation, originality and qualified views in TikTok Studio.",
        ),
        TIKTOK.replace("/pt_BR/", "/en/") if english else TIKTOK,
    )


def _reels(
    duration: float | None, display_ratio: float | None, audio: object, english: bool
) -> Profile:
    if display_ratio is None:
        ratio = _check(
            "info", english,
            "Proporção desconhecida: não foi possível conferir o 9:16 recomendado.",
            "Unknown aspect ratio: could not check the recommended 9:16 format.",
        )
    elif isclose(display_ratio, 9 / 16, rel_tol=1e-3):
        ratio = _check(
            "ok", english,
            "Proporção compatível com o 9:16 recomendado para Reels.",
            "Aspect ratio matches the recommended 9:16 format for Reels.",
        )
    else:
        ratio = _check(
            "warning", english,
            "Não está em 9:16. É uma recomendação de composição, não um bloqueio de publicação.",
            "Not 9:16. This is a framing recommendation, not a restriction on posting.",
        )
    checks = [ratio]
    if duration is None:
        checks.append(_check(
            "info", english,
            "Duração desconhecida: o aviso de alcance não pôde ser avaliado.",
            "Unknown duration: could not check whether the reach warning applies.",
        ))
    elif duration > 180:
        checks.append(_check(
            "warning", english,
            "Acima de 3 min: o Instagram informa que o Reel não será recomendado para novos públicos. Não é um bloqueio de upload.",
            "Over 3 minutes: Instagram says the Reel will not be recommended to new audiences. This does not block upload.",
        ))
    if audio is False:
        checks.append(_check(
            "info", english,
            "Sem faixa de áudio no arquivo. Confirme se o silêncio é intencional.",
            "No audio track in the file. Check whether the silence is intentional.",
        ))
    elif audio is not True:
        checks.append(_check(
            "info", english,
            "Faixa de áudio: presença não determinada.",
            "Could not determine whether the file has an audio track.",
        ))
    return _profile(
        "Instagram",
        "Reels",
        checks,
        _text(
            english,
            "Não verificada. Não há duração única para todas as modalidades. Confira o Painel Profissional, a modalidade disponível e os direitos do conteúdo.",
            "Not verified. There is no single length requirement across monetization options. Check what's available in your Professional Dashboard and confirm you have the rights to the content.",
        ),
        REELS,
    )


def _shorts(
    duration: float | None, display_ratio: float | None, codec: object, english: bool
) -> Profile:
    if duration is None:
        time = _check(
            "info", english,
            "Duração desconhecida: não foi possível conferir o limite de 3 min.",
            "Unknown duration: could not check the 3-minute limit.",
        )
    elif duration > 180:
        time = _check(
            "error", english,
            "Acima de 3 min: excede o limite de duração de Shorts.",
            "Over 3 minutes: exceeds the Shorts length limit.",
        )
    else:
        time = _check(
            "ok", english,
            "Até 3 min: atende ao critério de duração de Shorts.",
            "Up to 3 minutes: meets the Shorts length requirement.",
        )
    portrait_or_square = display_ratio is not None and (
        display_ratio <= 1 or isclose(display_ratio, 1, rel_tol=1e-6)
    )
    if display_ratio is None:
        ratio = _check(
            "info", english,
            "Proporção desconhecida: não foi possível conferir a orientação.",
            "Unknown aspect ratio: could not check the video orientation.",
        )
    elif portrait_or_square:
        ratio = _check(
            "ok", english,
            "Vídeo quadrado ou vertical: atende ao critério de proporção de Shorts.",
            "Square or vertical video: meets the Shorts aspect ratio requirement.",
        )
    else:
        ratio = _check(
            "error", english,
            "Vídeo horizontal: Shorts precisam ser quadrados ou verticais.",
            "Landscape video: Shorts must be square or vertical.",
        )
    checks = [time, ratio]
    if duration is not None and 60 < duration <= 180 and portrait_or_square:
        checks.append(_check(
            "warning", english,
            "Acima de 1 min, uma reivindicação ativa de Content ID bloqueia o Short. A checagem local não detecta reivindicações.",
            "An active Content ID claim blocks a Short over 1 minute. This local check cannot detect claims.",
        ))
    if not isinstance(codec, str) or codec.strip().lower() in {"", "unknown", "n/a", "desconhecido"}:
        checks.append(_check(
            "info", english,
            "Codec desconhecido. O YouTube recomenda H.264 para envios em MP4.",
            "Unknown codec. YouTube recommends H.264 for MP4 uploads.",
        ))
    elif codec.strip().lower() not in {"h264", "h.264", "avc", "avc1"}:
        checks.append(_check(
            "info", english,
            "H.264 em MP4 é uma recomendação do YouTube, não o único formato aceito.",
            "YouTube recommends H.264 in MP4, but accepts other formats.",
        ))
    return _profile(
        "YouTube",
        "Shorts",
        checks,
        _text(
            english,
            "Não verificada. Confira no YouTube Studio o Programa de Parcerias, o módulo de Shorts e eventuais reivindicações.",
            "Not verified. Check the YouTube Partner Program, the Shorts Monetization Module and any claims in YouTube Studio.",
        ),
        SHORTS.replace("hl=pt-BR", "hl=en") if english else SHORTS,
    )


def evaluate(meta: Mapping[str, object], lang: str = "pt-BR") -> list[Profile]:
    """Evaluate the display aspect ratio; return pt-BR by default or English for en."""
    english = lang.replace("_", "-").split("-", 1)[0].casefold() == "en"
    duration = _positive(meta.get("duration"))
    display_ratio = _positive(meta.get("display_ratio"))
    if display_ratio is None:
        width = _positive(meta.get("width"))
        height = _positive(meta.get("height"))
        if width is not None and height is not None:
            display_ratio = _positive(width / height)
    return [
        _tiktok(duration, english),
        _reels(duration, display_ratio, meta.get("has_audio"), english),
        _shorts(duration, display_ratio, meta.get("video_codec"), english),
    ]
